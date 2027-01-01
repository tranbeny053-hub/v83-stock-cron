"""The frame of the page: its words, its parts, its home-screen name, where it moves on a phone, and
the two lists beside the board (followed coins, history).

index.html is written in plain Vietnamese. The whole of app.js runs on it (page_stand_in.py). The
board itself is test_board.py's.
"""

from __future__ import annotations

import copy
import json
import re
from xml.etree import ElementTree

import fullscreen_goldens as goldens
import pytest
import test_accepted_state_rendering as harness
from fastapi.testclient import TestClient
from page_stand_in import APP, INDEX, ROOT, index_tree, run_page

from crypto_probability_engine.api.app import create_app
from crypto_probability_engine.config.settings import Settings
from tests.api.test_lean_reference_wiring import _analyze, _setup

HTML = INDEX.read_text(encoding="utf-8")
FOLD = "Thông tin khác (kỹ thuật)"
TECHNICAL = [
    "Overview",
    "Gates",
    "Market Data Quality",
    "Provider State",
    "Market Data v2 / Provider Observability",
    "Quant Signals",
    "News Add-on",
    "News Authority / Macro & Micro Context",
    "Debug / Raw JSON",
]
TABS = [
    ("board", "Tổng quan"),
    ("follow", "Theo dõi"),
    ("history", "Lịch sử"),
    ("tech", "Kỹ thuật"),
]


def _elements(node: dict, above: tuple[dict, ...] = ()) -> list[tuple[dict, tuple[dict, ...]]]:
    found = []
    for child in node["children"]:
        if isinstance(child, dict):
            found.append((child, above))
            found.extend(_elements(child, (*above, child)))
    return found


def _text(node: dict) -> str:
    inside = (one if isinstance(one, str) else _text(one) for one in node["children"])
    return " ".join("".join(inside).split())


def _classes(node: dict) -> list[str]:
    return node["attrs"].get("class", "").split()


ELEMENTS = _elements(index_tree())
BY_ID = {node["attrs"]["id"]: node for node, _ in ELEMENTS if "id" in node["attrs"]}
ABOVE = {id(node): above for node, above in ELEMENTS}


def test_the_page_is_vietnamese_and_named_ucpe() -> None:
    assert '<html lang="vi">' in HTML and "<title>UCPE</title>" in HTML
    lead = next(node for node, _ in ELEMENTS if "lead" in _classes(node))
    assert _text(lead) == "Máy đo rủi ro coin. Không báo mua, không báo bán."
    assert "<!--" not in HTML, "nothing waits in a comment"
    # One heading at a time: the sign-in's, and the signed-in page's. Never both.
    headings = [node for node, _ in ELEMENTS if node["tag"] == "h1"]
    assert [_text(node) for node in headings] == ["UCPE", "UCPE"]
    for node, name in zip(headings, ("loginPanel", "workspace"), strict=True):
        assert BY_ID[name] in ABOVE[id(node)], name
    assert "Ultimate Crypto Probability Engine" not in HTML
    # Every id is used once, and every id app.js asks for is there.
    ids = [node["attrs"]["id"] for node, _ in ELEMENTS if "id" in node["attrs"]]
    assert len(ids) == len(set(ids))
    asked = set(re.findall(r'querySelector\("#([\w-]+)"\)', APP.read_text(encoding="utf-8")))
    assert len(asked) > 30 and asked <= set(ids), asked - set(ids)


def test_no_english_sentence_stands_outside_dev_mode() -> None:
    """A page text either has a Vietnamese letter in it, or is on this short list. (A sign drawn by
    the page's own letters is no text: it is hidden from a screen reader.)"""

    allowed = {"UCPE", "Coin", "© 2026 Kha"}
    vietnamese = re.compile(r"[àáâãèéêìíòóôõùúýăđĩũơưạ-ỹ]", re.IGNORECASE)
    seen = 0
    for node, above in ELEMENTS:
        chain = (*above, node)
        if any(one["attrs"].get("id") == "devPanel" or one["tag"] == "i" for one in chain):
            continue
        labels = [node["attrs"].get(name) for name in ("aria-label", "title", "placeholder")]
        own = [" ".join(one.split()) for one in node["children"] if isinstance(one, str)]
        for text in filter(None, [*labels, *own]):
            seen += 1
            assert text in allowed or vietnamese.search(text), text
    assert seen > 60


def test_the_tabs_are_real_buttons_in_the_owners_order() -> None:
    nav = next(node for node, _ in ELEMENTS if node["tag"] == "nav")
    buttons = [node for node in nav["children"] if isinstance(node, dict)]
    signs = ["\ue008", "\ue006", "\ue005", "\ue007"]
    assert [(one["attrs"]["data-tab"], _text(one)) for one in buttons] == [
        (name, f"{sign}{text}") for (name, text), sign in zip(TABS, signs, strict=True)
    ]
    assert all(one["tag"] == "button" and one["attrs"]["type"] == "button" for one in buttons)
    assert [one["attrs"].get("aria-current") for one in buttons] == ["page", *[None] * 3]
    for one in buttons:
        icon, label = (child for child in one["children"] if isinstance(child, dict))
        assert icon["tag"] == "i" and icon["attrs"]["aria-hidden"] == "true"
        assert label["tag"] == "span"


def test_the_open_part_is_marked_and_is_the_board_again_after_a_sign_out() -> None:
    result = run_page(
        """
  serve = () => ({ status: 200, body: {} });
  await fire($("#loginForm"), "submit");
  const tabs = $("nav").querySelectorAll("button");
  const see = () => ({
    current: tabs.filter((one) => one.getAttribute("aria-current") === "page").map((one) =>
      one.dataset.tab),
    parts: tabs.map((one) => one.dataset.tab).filter((name) => !hidden(`#tab-${name}`)),
  });
  const out = [see()];
  const asked = [];
  for (const tab of tabs) {
    const before = requests.length;
    await fire(tab, "click");
    out.push(see());
    asked.push(requests.slice(before).map((one) => `${one.method} ${one.path}`));
  }
  await fire($("#logoutButton"), "click");
  out.push(see());
  return { out, asked };
"""
    )
    opened = ["board", *(name for name, _ in TABS), "board"]
    assert result["out"] == [{"current": [name], "parts": [name]} for name in opened]
    # Each list is read when its part is opened; no part starts anything.
    assert result["asked"] == [
        [],
        ["GET /v1/runs", "GET /v1/watchlist"],
        ["GET /v1/runs"],
        ["GET /v1/system_status"],
    ]


def test_the_one_choice_reads_plainly_and_sends_what_it_always_sent() -> None:
    selects = [node for node, _ in ELEMENTS if node["tag"] == "select"]
    names = ["news", "recentSymbolFilter", "recentTimeframeFilter", "recentModeFilter"]
    assert [node["attrs"]["id"] for node in selects] == names, "no choice of a timeframe"
    found = (one for one in BY_ID["news"]["children"] if isinstance(one, dict))
    assert [(one["attrs"].get("value"), _text(one)) for one in found] == [
        ("METRICS_ONLY", "Không đọc tin tức"),
        ("NEWS_ADDON", "Có đọc tin tức"),
    ]
    for node in selects:
        label = next(
            (one for one, _ in ELEMENTS if one["attrs"].get("for") == node["attrs"]["id"]), None
        )
        assert label and _text(label), node["attrs"]["id"]


def test_dev_mode_stays_technical_and_carries_the_build() -> None:
    dev = BY_ID["devPanel"]
    assert "data-keep-text" in dev["attrs"] and dev["attrs"]["lang"] == "en"
    assert "Dev Mode is disabled in this deployment." in _text(dev)
    marked = [above for node, above in ELEMENTS if "data-build-fingerprint" in node["attrs"]]
    assert len(marked) == 1 and dev in marked[0], "the build is Dev Mode's, not the header's"
    # What storage said and the session stand at the foot of every part.
    for name in ("persistenceStatusBadge", "sessionStatus"):
        above = next(above for node, above in ELEMENTS if node is BY_ID[name])
        assert "floor" in _classes(above[-1]), name
    # The switch of the falling coins is the page's own, in Vietnamese: Dev Mode is not.
    switch = BY_ID["rainSwitch"]
    assert BY_ID["tab-tech"] in ABOVE[id(switch)] and dev not in ABOVE[id(switch)]
    assert _text(switch) == "Mưa tiền ở màn hình vào app"


def test_the_page_keeps_to_the_content_security_policy() -> None:
    """Self only: no inline script or style, no handler attribute, no outside resource."""

    for node, _ in ELEMENTS:
        assert node["tag"] != "style" and "style" not in node["attrs"], node["tag"]
        assert not [name for name in node["attrs"] if name.startswith("on")], node["tag"]
        assert not any("data:" in value for value in node["attrs"].values()), node["tag"]
        for name in ("src", "href"):
            value = node["attrs"].get(name)
            assert value is None or re.match(r"/(?!/)", value), value
        if node["tag"] == "script":
            assert node["attrs"]["src"].startswith("/app.js?v=") and not _text(node)


def test_the_sign_in_is_a_real_form_and_the_wish_hangs_in_the_scene_alone() -> None:
    form = BY_ID["loginForm"]
    code = BY_ID["accessCode"]
    assert form["tag"] == "form" and BY_ID["loginPanel"] in ABOVE[id(form)]
    assert form in ABOVE[id(code)] and form in ABOVE[id(BY_ID["loginStatus"])]
    assert (code["attrs"]["type"], code["attrs"]["autocomplete"]) == (
        "password",
        "current-password",
    )
    assert "readonly" not in code["attrs"] and "value" not in code["attrs"]
    label = next(node for node, _ in ELEMENTS if node["attrs"].get("for") == "accessCode")
    assert _text(label) == "Mã vào app"
    # The wish is drawn in the scene behind the page: never a text beside a result.
    app = APP.read_text(encoding="utf-8")
    scene = app[app.index("// DECOR-BEGIN") : app.index("// DECOR-END")]
    outside = HTML + app.replace(scene, "")
    assert "PHÁT TÀI" in scene.upper()
    assert "PHÁT TÀI" not in outside.upper() and "PHÁT LỘC" not in outside.upper()


def test_the_honesty_line_stands_first_under_the_header_on_every_part() -> None:
    page = next(node for node, _ in ELEMENTS if "page" in _classes(node))
    header = next(one for one in BY_ID["workspace"]["children"] if isinstance(one, dict))
    assert header["tag"] == "header" and page["tag"] == "main"
    shown = [one for one in page["children"] if isinstance(one, dict)]
    assert "unseen" in _classes(shown[0]) and shown[0]["tag"] == "h1"
    assert shown[1] is BY_ID["honestyLine"]
    # The line the owner approved on 2026-12-29 (point 6), whole.
    assert _text(shown[1]) == (
        "Các con số ở đây là ước tính chưa được kiểm chứng. Không phải lời khuyên tài chính, không "
        "hứa có lãi."
    )
    # Outside every part, so that no tab hides it.
    parts = [BY_ID[f"tab-{name}"] for name, _ in TABS]
    assert all(part in shown for part in parts)
    assert not any(part in ABOVE[id(BY_ID["honestyLine"])] for part in parts)


def test_the_one_main_button_looks_like_no_other() -> None:
    """Yellow and large: into the app, the analysis, and the sheet's own. Every other button is a
    quiet one, or one of the few with a look of its own."""

    main, own = set(), set()
    for node, _ in ELEMENTS:
        if node["tag"] != "button" or "data-tab" in node["attrs"]:
            continue
        kinds = [name for name in ("go", "quiet") if name in _classes(node)]
        if node["attrs"].get("id") in ("brand", "rainSwitch", "logoutButton", "why", "againHere"):
            own.add(node["attrs"]["id"])
            assert kinds == []
        else:
            assert len(kinds) == 1, node["attrs"]
            if kinds == ["go"]:
                main.add(_text(node))
    assert own == {"brand", "rainSwitch", "logoutButton", "why", "againHere"}
    assert main == {"Vào app", "Phân tích", "Đã hiểu"}


def test_the_home_screen_name_and_icon_and_no_service_worker() -> None:
    manifest = json.loads((ROOT / "frontend" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest == {
        "name": "UCPE",
        "short_name": "UCPE",
        "lang": "vi",
        "start_url": "/",
        "display": "standalone",
        "icons": [
            {"src": "/assets/icon.svg", "sizes": "any", "type": "image/svg+xml"},
            {"src": "/assets/icon-180.png", "sizes": "180x180", "type": "image/png"},
        ],
    }
    links = {
        node["attrs"]["rel"]: node["attrs"]["href"] for node, _ in ELEMENTS if node["tag"] == "link"
    }
    assert links["manifest"] == "/manifest.json"
    assert links["apple-touch-icon"] == "/assets/icon-180.png"
    assert links["icon"] == "/assets/icon.svg"
    metas = {node["attrs"].get("name"): node["attrs"].get("content") for node, _ in ELEMENTS}
    assert metas["theme-color"] == "#0b0611" and "viewport-fit=cover" in metas["viewport"]
    for name in ("app.js", "index.html", "manifest.json"):
        text = (ROOT / "frontend" / name).read_text(encoding="utf-8").lower()
        assert "serviceworker" not in text and "service-worker" not in text, name
    # The app serves the files without a sign-in. The PNG, which an iPhone needs, is kept as text.
    client = TestClient(create_app(Settings(data_mode="fixture")))
    served = client.get("/manifest.json")
    assert served.status_code == 200 and served.json() == manifest
    drawn = client.get("/assets/icon.svg")
    assert drawn.status_code == 200 and drawn.headers["content-type"].startswith("image/svg+xml")
    assert ElementTree.fromstring(drawn.text).tag == "{http://www.w3.org/2000/svg}svg"
    picture = client.get("/assets/icon-180.png")
    assert picture.status_code == 200 and picture.headers["content-type"] == "image/png"
    assert picture.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert [int.from_bytes(picture.content[at : at + 4]) for at in (16, 20)] == [180, 180]


def test_no_vietnamese_text_instructs_or_promises() -> None:
    """As test_frontend_contains_no_unsafe_decision_wording, for the page's own language."""

    app = re.sub(r"^\s*//.*$", "", APP.read_text(encoding="utf-8"), flags=re.MULTILINE)
    combined = " ".join((HTML + app).lower().split())
    # The one sentence that says it, to deny it (under the board).
    denial = "bảng này không nói nên mua coin nào."
    assert combined.count(denial) == 1
    combined = combined.replace(denial, "")
    for phrase in (
        *("mua ngay", "bán ngay", "nên mua", "nên bán", "chắc chắn lãi", "chắc chắn có lãi"),
        *("đảm bảo có lãi", "bảo đảm có lãi", "cam kết lãi", "lệnh an toàn", "coin an toàn"),
        *("tốt nhất để mua", "đáng mua", "sắp tăng", "sắp giảm", "tỷ lệ thắng"),
    ):
        assert phrase not in combined, phrase


# ---- where the page moves

# Where things stand, by class or id, as [top, bottom]; a phone is what styles.css calls one.
_PLACES = """
window.innerHeight = 844;
window.matchMedia = (query) => ({
  matches: query.includes("max-width: 899px") ? phone : calm && query.includes("reduce"),
});
const moved = [];
FakeElement.prototype.getBoundingClientRect = function () {
  const [top, bottom] = places[this.className.split(" ")[0]] ?? places[this.attributes.id] ??
    [0, 0];
  return { top, bottom, left: 0, width: 0, height: bottom - top };
};
FakeElement.prototype.scrollIntoView = function (how) { moved.push([this.attributes.id, how]); };
window.scrollTo = (how) => { moved.push(["top", how]); };
window.scrollBy = (how) => { moved.push(["by", how]); };
"""
UP = {"behavior": "smooth", "block": "start"}
_PASTES = """
  const out = [];
  for (const [text, how] of pastes) {
    moved.length = 0;
    await paste(text, how);
    out.push([moved.map(([id, how]) => [id, how]), focused === $("#radarText"), chips()]);
  }
  return out;
"""


@pytest.mark.parametrize("phone", [True, False])
def test_a_paste_with_coins_closes_the_keyboard_and_brings_them_up_on_a_phone(phone: bool) -> None:
    message = "RADAR\n1. STRK/USDT (…)\n2. HOME/USDT (…)"
    coins = ["STRK", "HOME"]
    result = run_page(
        _PASTES,
        before=_PLACES,
        places={},
        phone=phone,
        calm=False,
        pastes=[
            (message, {"inputType": "insertFromPaste"}),
            # A phone's keyboard puts its clipboard in as one text.
            (message, {"inputType": "insertText", "data": message}),
            # Typing, letter by letter or as a word the keyboard is still composing.
            (message, {"inputType": "insertText", "data": "T"}),
            (message, {"inputType": "insertCompositionText", "data": "HOME/USDT"}),
            (message, {"inputType": "deleteContentBackward", "data": None}),
            (message, {}),
            # A paste that names no coin: the list stays, and so does the page.
            ("không có coin nào", {"inputType": "insertFromPaste"}),
        ],
    )
    brought = [[["coinCount", UP]], False, coins]
    still = [[], True, coins]
    assert result == ([brought] * 2 if phone else [still] * 2) + [still] * 5


@pytest.mark.parametrize("phone", [True, False])
@pytest.mark.parametrize("link", [{"address": "?coins=STRK"}, {"fragment": "#coins=STRK"}])
def test_an_addresss_coins_are_brought_up_once_after_the_sign_in(link: dict, phone: bool) -> None:
    result = run_page(
        """
  const seen = () => moved.splice(0).map(([id]) => id).filter((id) => id !== "top");
  const out = [seen()];
  const signIn = async () => {
    serve = () => ({ status: 200, body: {} });
    await fire($("#loginForm"), "submit");
    out.push(seen());
  };
  await signIn();
  await fire($("#logoutButton"), "click");
  await signIn();
  // A second link while the page is open brings its own coins up.
  await openLink("#coins=HOME");
  out.push(seen(), chips());
  await openLink("#coins=");
  out.push(seen());
  return out;
""",
        before=_PLACES,
        places={},
        phone=phone,
        calm=False,
        **link,
    )
    once = ["coinCount"] if phone else []
    # A part after # that names no coin: what `?coins=` says stands again, where there is one.
    back = once if "address" in link else []
    assert result == [[], once, [], once, ["HOME"], back]


@pytest.mark.parametrize("phone", [True, False])
def test_they_are_brought_up_at_once_where_the_session_is_still_open(phone: bool) -> None:
    result = run_page(
        "return [moved.map(([id]) => id), chips(), analyses().length];",
        before=_PLACES + "serve = () => ({ status: 200, body: {} });",
        places={},
        phone=phone,
        calm=False,
        fragment="#coins=STRK,HOME",
    )
    assert result == [["top", *(["coinCount"] if phone else [])], ["STRK", "HOME"], 0]


def test_an_address_without_a_coin_moves_nothing() -> None:
    result = run_page(
        """
  serve = () => ({ status: 200, body: {} });
  await fire($("#loginForm"), "submit");
  return moved.filter(([id]) => id !== "top");
""",
        before=_PLACES,
        places={},
        phone=True,
        calm=False,
        address="?coins=$$",
        fragment="#coins=%E0%A4%A",
    )
    assert result == []


@pytest.mark.parametrize("calm", [False, True])
@pytest.mark.parametrize(
    ("phone", "bottom", "by"),
    # The band stands at 700; the header ends at 74 and the part that stays in sight is 150 high.
    [(True, 800, 476), (True, 2000, 476), (False, 2000, 476), (False, 840, None)],
)
def test_the_board_and_an_opened_detail_are_brought_where_they_can_be_read(
    phone: bool, bottom: int, by: int | None, calm: bool
) -> None:
    """A new board begins at the top. A detail's band comes up under the part that stays in sight;
    on a computer nothing moves while the detail is seen whole. Who asked for less motion gets
    none."""

    result = run_page(
        """
  serve = (path) => ({ status: 200, body: path === "/v1/analyze" ? payload : {} });
  await fire($("#loginForm"), "submit");
  await type("#radarText", "AA/USDT");
  moved.length = 0;
  await fire($("#start"), "click");
  const out = [moved.splice(0)];
  await fire($("#cell-AA-1H"), "click");
  out.push(moved.splice(0));
  // Another timeframe of the same coin, from the row in sight: the page stands still.
  await fire($("#six").querySelectorAll("button")[3], "click");
  return [...out, moved];
""",
        before=_PLACES,
        places={"band": [700, 900], "marquee": [0, 74], "pin": [300, 450], "detail": [900, bottom]},
        phone=phone,
        calm=calm,
        payload=goldens._analysis(),
    )
    behavior = "auto" if calm else "smooth"
    assert result[0] == [["top", {"top": 0, "behavior": behavior}]]
    assert result[1] == ([["by", {"top": by, "behavior": behavior}]] if by else [])
    assert result[2] == []


# ---- the followed coins

_FOLLOW = """
  let answer = () => ({ status: 500, body: {} });
  let runs = [];
  serve = (path) => path === "/v1/analyze" ? answer() : { status: 200, body:
    path === "/v1/watchlist" ? { symbols: ["DATA/USDT", "AVAX/USDT"], persistence_status: "OK" }
    : path === "/v1/runs" ? { runs, source: "durable" } : {} };
  await fire($("#loginForm"), "submit");
  const tab = (at) => fire($("nav").querySelectorAll("button")[at], "click");
  const rows = () => $("#watchlistList").querySelectorAll("li");
"""


def test_a_followed_coin_is_analysed_alone_by_its_own_button_and_by_nothing_else() -> None:
    result = run_page(
        _FOLLOW
        + """
  await type("#radarText", "STRK/USDT");
  await tab(1);
  const out = [rows().map((row) => visibleTexts(row)), analyses().length];
  const buttons = () => rows().map((row) => row.querySelectorAll("button")[0]);
  out.push(buttons().map((one) => [one.textContent, one.getAttribute("aria-label")]));
  // While one runs, no other button takes a press.
  let letGo = [];
  answer = () => new Promise((done) => letGo.push(done));
  void fire(buttons()[1], "click");
  await settle();
  const sent = () => analyses().map((one) => `${one.body.symbol} ${one.body.timeframe}`);
  out.push(sent(), $("nav").querySelector("[aria-current]").dataset.tab,
    $("#bands").querySelectorAll(".name").map((one) => one.childNodes[0].textContent), chips());
  await tab(1);
  out.push(buttons().map((one) => Boolean(one.disabled)));
  await fire(buttons()[0], "click");
  out.push(sent().length);
  for (const done of letGo.splice(0)) done({ status: 500, body: {} });
  await settle();
  out.push(buttons().map((one) => Boolean(one.disabled)));
  return out;
""",
        observed=True,
    )
    never = "Chưa có lần phân tích nào gần đây."
    assert result[0] == [
        [name, "Phân tích 6 khung", "Bỏ", never] for name in ("DATA", "AVAX")
    ], "the coin's own name, never translated"
    assert result[1] == 0
    assert result[2] == [
        ["Phân tích 6 khung", f"Phân tích {name}, cả 6 khung giờ"] for name in ("DATA", "AVAX")
    ]
    assert result[3] == [f"AVAX {frame}" for frame in ("15m", "1H", "4H", "1D", "1W", "1M")]
    assert result[4:6] == ["board", ["AVAX"]]
    assert result[6] == ["STRK"], "the list for the next press stays the person's own"
    assert result[7:] == [[True, True], 6, [False, False]]


def test_a_followed_coin_is_left_out_by_its_own_button() -> None:
    result = run_page(
        _FOLLOW
        + """
  await tab(1);
  const sent = requests.length;
  const last = () => rows()[1].querySelectorAll("button").at(-1);
  const out = [last().getAttribute("aria-label")];
  await fire(last(), "click");
  return [...out, requests.slice(sent).map((one) => `${one.method} ${one.path}`)[0],
    analyses().length];
""",
        observed=True,
    )
    assert result == ["Bỏ AVAX khỏi danh sách", "DELETE /v1/watchlist/AVAX%2FUSDT", 0]


def test_a_followed_coin_says_when_it_was_last_analysed() -> None:
    result = run_page(
        _FOLLOW
        + """
  const run = (symbol, at, frame) => ({ run_id: "r", symbol, normalized_symbol: symbol,
    as_of_utc: at, primary_timeframe: frame, analysis_mode: "METRICS_ONLY" });
  runs = [run("AVAX/USDT", "2020-12-29T02:06:00Z", "4H"), run("AVAX/USDT", "2020-01-01T00:00:00Z",
    "1D"), run("DATA/USDT", null, null)];
  await tab(1);
  return rows().map((row) => row.querySelector(".when").textContent);
"""
    )
    assert result == [
        "Phân tích gần nhất: không rõ giờ",
        "Phân tích gần nhất: 09:06 ngày 29/12/2020 · khung 4 giờ",
    ]


# ---- the history


def _history(payload: dict) -> dict:
    return goldens._reopened(payload)


_HISTORY = """
  const stored = Object.fromEntries(records.map((one) => [one.row.run_id, one.detail]));
  let answerRecord = (id) => stored[id] ? { status: 200, body: stored[id] }
    : { status: 404, body: { detail: { error: { message: "Run not found." } } } };
  serve = (path) => {
    if (path === "/v1/runs") return { status: 200, body: { source: "durable",
      runs: records.map((one) => one.row) } };
    const [, id] = path.split("/v1/analyze/detail/");
    return id ? answerRecord(decodeURIComponent(id)) : { status: 200, body: {} };
  };
  await fire($("#loginForm"), "submit");
  await fire($("nav").querySelectorAll("button")[2], "click");
  const rows = () => $("#recentList").querySelectorAll("li").filter((one) =>
    one.parent === $("#recentList"));
  const open = (at) => fire(rows()[at].querySelector("button"), "click");
  const records_ = () => $("#recentList").querySelectorAll(".detail");
"""
WITHOUT = (
    "Bản đã lưu không kèm vạch đỏ, ba khả năng (lên, đứng yên, xuống) và mức có thể mất trong "
    "24 giờ. Phân tích lại sẽ cho kết quả mới, không khôi phục số cũ."
)


@pytest.fixture(scope="module")
def records() -> list[dict]:
    one, two = goldens._analysis(tail=True), goldens._analysis()
    found = [_history(one), _history(two)]
    found[1]["row"].update(symbol="BLOCK/USDT", normalized_symbol="BLOCK/USDT")
    gone = {**found[1]["row"], "run_id": "run_gone", "detail_available": False}
    lost = {**found[1]["row"], "run_id": "run_lost", "analysis_mode": "NEWS_ADDON"}
    return [*found, {"row": gone, "detail": {}}, {"row": lost, "detail": None}]


def test_a_row_of_the_history_says_what_the_backend_knows_of_the_run(records: list) -> None:
    rows = run_page(
        _HISTORY + "return rows().map((row) => visibleTexts(row));",
        records=records,
        observed=True,
    )
    said = r"\d\d:\d\d ngày \d+/\d+(/\d+)?"
    for texts, name in zip(rows, ("BTC", "BLOCK", "BLOCK", "BLOCK"), strict=True):
        assert texts[0] == f"{name} · 1 giờ", "a name is never translated"
        whole = "".join(texts[1:])
        assert re.search(said, whole)
        # Real prices are the rule and are not said in every row.
        assert "·OKX·" in whole.replace(" ", "") and "Dữ liệu" not in whole
        # No result and no save state: the list does not know them.
        assert "NO_TRADE" not in whole and "lưu" not in whole.lower().replace("lưu trữ", "")
    assert "Xem lại" in rows[0] and "Xem lại" not in rows[2]
    assert rows[2][-1] == "Không còn phần chi tiết sau khi app khởi động lại."
    assert "Không đọc tin tức" in rows[0][-1] and "Có đọc tin tức" in rows[3][-1]


def test_the_filter_writes_the_timeframes_out_like_the_rows(records: list) -> None:
    rows = copy.deepcopy(records[:2])
    rows[1]["row"].update(primary_timeframe="1M")
    result = run_page(
        _HISTORY
        + """
  const pick = $("#recentTimeframeFilter");
  const out = [pick.children.map((one) => [one.value, one.textContent])];
  pick.value = "1M";
  await fire(pick, "change");
  return [...out, rows().map((row) => visibleTexts(row)[0])];
""",
        records=rows,
        observed=True,
    )
    assert result == [
        [["", "Tất cả khung giờ"], ["1H", "1 giờ"], ["1M", "1 tháng"]],
        ["BLOCK · 1 tháng"],
    ]


def test_only_what_is_not_real_data_is_said_in_a_row(records: list) -> None:
    demo = copy.deepcopy(records[:2])
    demo[0]["row"].update(data_source="FIXTURE_DEMO", is_live_data=False)
    demo[1]["row"].update(data_source="CROSS_PROVIDER", is_live_data=True)
    rows = run_page(
        _HISTORY + "return rows().map((row) => visibleTexts(row).join(' '));",
        records=demo,
        observed=True,
    )
    assert "Dữ liệu thử · Không phải dữ liệu thật" in rows[0]
    assert "Binance và OKX" in rows[1] and "ữ liệu" not in rows[1]


def test_a_stored_record_opens_under_its_own_row_and_analyses_nothing(records: list) -> None:
    result = run_page(
        _HISTORY
        + """
  const sent = requests.length;
  await open(0);
  const see = () => records_().map((one) => rows().indexOf(one.parent));
  const one = records_()[0];
  const heads = (node) => node.querySelectorAll(".detail-section").map((part) =>
    part.children[0].textContent);
  const out = { where: see(), title: one.querySelector("h3").textContent,
    line: one.querySelector("header").querySelector("p").textContent,
    open: heads(one.querySelector(".parts")), said: visibleTexts(one.querySelector(".parts")),
    fold: one.querySelectorAll("summary").map((fold) => fold.textContent),
    expanded: rows()[0].querySelector("button").getAttribute("aria-expanded"),
    asked: requests.slice(sent) };
  openFolds(one);
  out.inside = heads(one.querySelectorAll(".fold").at(-1));
  // One at a time, and the same button closes it again.
  await open(1);
  out.second = [see(), rows()[0].querySelector("button").getAttribute("aria-expanded")];
  await open(1);
  out.closed = see();
  await open(1);
  await fire(records_()[0].querySelector("header button"), "click");
  out.byItsButton = [see(), focused === rows()[1].querySelector("button")];
  out.posts = requests.filter((one) => one.method !== "GET").map((one) => one.path);
  return out;
""",
        records=records,
    )
    run_id = records[0]["row"]["run_id"]
    assert result["where"] == [0] and result["title"] == "BTC · 1 giờ"
    # It says what a record never holds, then opens on the head of the result, in the words of a
    # live analysis (the owner's ruling of 2026-12-29, point 2), and says each thing once.
    saved = records[0]["detail"]["saved_run_view"]
    head = saved["no_trade_headline"]
    assert head == "NO_TRADE: app không báo mua hay bán" and result["open"] == []
    assert result["said"] == [
        *(WITHOUT, "Kết quả kiểm tra", head),
        *(block["detail"] for block in saved["gates"]["blocks"]),
        saved["gates"]["framing"],
    ]
    assert result["line"] == "Khung 1H, phân tích lúc 19:00 ngày 6/6 (giờ Việt Nam)"
    older = "Công thức cũ: chỉ dùng cho các cổng an toàn và phần chấm điểm"
    assert result["fold"] == [older, FOLD] and result["expanded"] == "true"
    assert result["asked"] == [{"path": f"/v1/analyze/detail/{run_id}", "method": "GET"}]
    assert result["inside"] == ["Saved analysis", "Model Quality", *TECHNICAL]
    assert result["second"] == [[1], "false"]
    assert result["closed"] == [] and result["byItsButton"] == [[], True]
    assert result["posts"] == ["/v1/auth/login"], "no analysis was asked for"


def test_a_record_whose_gates_said_another_thing_has_no_such_head(records: list) -> None:
    other = copy.deepcopy(records)
    for one, head in zip(other, (None, " "), strict=False):
        one["detail"]["saved_run_view"]["no_trade_headline"] = head
    views = [one["detail"]["saved_run_view"] for one in other[:2]]
    reasons = [view["gates"]["blocks"][0]["detail"] for view in views]
    result = run_page(
        _HISTORY
        + """
  const out = [];
  for (const at of [0, 1]) {
    await open(at);
    out.push(visibleTexts(records_()[0].querySelector(".parts")).slice(0, 3));
  }
  return out;
""",
        records=other,
    )
    assert result == [[WITHOUT, "Kết quả kiểm tra", reason] for reason in reasons]


def test_a_stored_reference_keeps_its_display_in_sight_and_is_no_old_figure() -> None:
    """Its percentages count what happened; they are not the older formula's, so they do not stand
    under "không tốt hơn tung đồng xu"."""

    with pytest.MonkeyPatch.context() as patch:
        _setup(patch)
        served = _history(_analyze(symbol="BTC"))
    saved = served["detail"]["saved_run_view"]
    result = run_page(
        _HISTORY
        + """
  await open(0);
  const one = records_()[0];
  const out = { said: visibleTexts(one.querySelector(".parts")),
    fold: one.querySelectorAll("summary").map((fold) => fold.textContent) };
  openFolds(one);
  out.whole = visibleTexts(one, ["raw-json"]);
  return out;
""",
        records=[served],
    )
    assert result["fold"] == [FOLD]
    display = saved["reference"]
    assert display["title"] == "Descriptive reference"
    for key, text in display.items():
        assert (text in result["said"]) is (key != "history_line"), key
    assert "In band (inside the decision band)" in result["said"]
    assert result["said"][-1] == saved["evidence"]["level"]
    assert result["whole"].count("Up (above the band)") == 1, "each figure once"
    assert saved["range"]["explanation"] in result["whole"]


def test_a_record_that_cannot_be_read_says_so_and_a_late_one_opens_nowhere(records: list) -> None:
    result = run_page(
        _HISTORY
        + """
  await open(3);
  const out = [visibleTexts(records_()[0])];
  // The next one is asked for before the first has answered: only the last one opens.
  let letGo = [];
  const real = answerRecord;
  answerRecord = (id) => new Promise((done) => letGo.push(() => done(real(id))));
  void open(0);
  await settle();
  void open(1);
  await settle();
  for (const go of letGo.reverse()) go();
  await settle();
  out.push(records_().map((one) => rows().indexOf(one.parent)));
  // A filter draws the list anew: nothing of the old one stays open.
  $("#recentSymbolFilter").value = "BLOCK/USDT";
  await fire($("#recentSymbolFilter"), "change");
  return [...out, records_().length, rows().length, shownText("#recentStatus")];
""",
        records=records,
        observed=True,
    )
    unavailable = "Không có phần chi tiết cho kết quả này."
    assert result[0] == ["BLOCK · 1 giờ", "Đóng", unavailable]
    assert result[1:] == [[1], 0, 3, "3 lần phân tích gần đây."]


def test_three_hundred_rows_are_shown(records: list) -> None:
    many = [{**records[0], "row": {**records[0]["row"], "run_id": f"r{at}"}} for at in range(300)]
    assert run_page(_HISTORY + "return rows().length;", records=many) == 300


# ---- what a person reads when the service is not reached, or refuses

UNREACHED = "Không kết nối được với app. Hãy kiểm tra mạng rồi thử lại."


def test_without_a_network_every_screen_speaks_the_pages_own_vietnamese() -> None:
    result = run_page(
        """
  const online = globalThis.fetch;
  const offline = async () => { throw new TypeError(browserText); };
  const out = {};
  globalThis.fetch = offline;
  await fire($("#loginForm"), "submit");
  out.signIn = shownText("#loginStatus");
  globalThis.fetch = online;
  serve = () => ({ status: 200, body: {} });
  await fire($("#loginForm"), "submit");
  globalThis.fetch = offline;
  await type("#radarText", "STRK/USDT");
  await fire($("#start"), "click");
  out.board = shownText(".fails");
  const tab = (at) => fire($("nav").querySelectorAll("button")[at], "click");
  await tab(2);
  out.history = shownText("#recentStatus");
  await tab(1);
  out.watchlistLoad = $("#watchlistStatus").getAttribute("title") ?? $("#watchlistStatus").title;
  $("#watchlistInput").value = "AVAX";
  await fire($("#watchlistForm"), "submit");
  out.watchlistChange = shownText("#watchlistStatus");
  // Still signed in: that is said at the foot of the page, and brought into sight.
  let seen = 0;
  $("#sessionStatus").scrollIntoView = () => { seen += 1; };
  await fire($("#logoutButton"), "click");
  out.logout = [shownText("#sessionStatus"), seen, hidden("#workspace")];
  out.page = visibleTexts(document.body, ["raw-json"]).join("\\n");
  return out;
""",
        observed=True,
        browserText="Failed to fetch",
        before="""
// As in a browser: the property is the attribute.
Object.defineProperty(FakeElement.prototype, "title", {
  get() { return this.getAttribute("title") ?? ""; },
  set(value) { this.setAttribute("title", value); },
});
""",
    )
    page = result.pop("page")
    assert result == {
        "signIn": UNREACHED,
        "board": f"Cả 6 khung giờ: {UNREACHED}",
        "history": f"Không tải được lịch sử: {UNREACHED}",
        "watchlistLoad": UNREACHED,
        "watchlistChange": f"Chưa lưu được danh sách theo dõi. {UNREACHED}",
        "logout": ["Đăng xuất không thành công, bạn vẫn đang đăng nhập.", 1, False],
    }
    for text in ("Failed to fetch", "Load failed", "Unable to reach"):
        assert text not in page


def test_a_refused_watchlist_entry_says_what_is_wrong_with_it() -> None:
    result = run_page(
        """
  serve = () => ({ status: 200, body: {} });
  await fire($("#loginForm"), "submit");
  await fire($("nav").querySelectorAll("button")[1], "click");
  $("#watchlistInput").value = "AVAX";
  const out = [];
  for (const [status, message] of answers) {
    serve = () => ({ status, body: message ? { detail: { error: { message } } } : {} });
    await fire($("#watchlistForm"), "submit");
    out.push(shownText("#watchlistStatus"));
  }
  return out;
""",
        observed=True,
        answers=[
            (400, "Invalid or unsupported symbol."),
            (400, "Watchlist limit is 20 symbols."),
            (400, None),
            (500, "Unexpected backend failure."),
        ],
    )
    failed = "Chưa lưu được danh sách theo dõi."
    again = f"{failed} Chưa lưu được thay đổi. Hãy thử lại sau ít phút."
    assert result == [
        f"{failed} Không nhận ra coin này. Hãy nhập tên coin như STRK hoặc STRK/USDT.",
        f"{failed} Danh sách theo dõi tối đa 20 coin.",
        again,
        again,
    ]


def test_a_coins_name_is_marked_wherever_it_stands_alone() -> None:
    """A coin can be called DATA or BLOCK: its name is never looked up in the table. (The board's
    names are test_board.py's, the lists' stand above.)"""

    result = run_page(
        """
  VI_TEXTS["DATA"] = "dịch sai";
  VI_TEXTS["All symbols"] = "dịch được";
  const run = { symbol: "DATA", analysis_mode: "METRICS_ONLY", as_of_utc: null };
  populateRecentFilters([run]);
  await type("#radarText", "DATA/USDT");
  await settle();
  return [$("#recentSymbolFilter").querySelectorAll("option").map((one) => one.textContent),
    chips()];
""",
        observed=True,
    )
    assert result == [["dịch được", "DATA"], ["DATA"]]


def test_the_detail_of_the_board_holds_everything_the_panel_held() -> None:
    """Its technical part: the same sections in the same order, for every kind of analysis."""

    with pytest.MonkeyPatch.context() as patch:
        _setup(patch)
        served = _analyze(symbol="BTC")
        plain = _analyze(symbol="XRP")
    inside = run_page(
        """
  return cases.map((payload) => {
    showDetail(payload, payload.detail_view);
    return detailPanel.querySelectorAll(".fold > .detail-section, .fold .detail-section")
      .map((one) => one.children[0].textContent);
  });
""".replace('".fold > .detail-section, .fold .detail-section"', '".fold .detail-section"'),
        cases=[plain, served, harness._analysis("1H", claim=True)],
    )
    whole = ["Decision view", "Decision", "Model Quality", *TECHNICAL]
    assert inside == [whole, [one for one in whole if one != "Model Quality"], whole]
