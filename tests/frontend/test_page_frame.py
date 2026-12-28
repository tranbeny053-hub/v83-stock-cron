"""The frame of the page: its words, its tabs, its home-screen name, and what a detail opens on.

index.html is written in plain Vietnamese; every id, name and option value app.js reads is what it
was. The whole of app.js runs on it (page_stand_in.py).
"""

from __future__ import annotations

import json
import re
from typing import Any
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
TABS = [
    ("batch", "Nhiều coin"),
    ("single", "Một coin"),
    ("watchlist", "Theo dõi"),
    ("recent", "Lịch sử"),
    ("dev", "Kỹ thuật"),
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


def _inside(node: dict, class_name: str) -> bool:
    return any(class_name in _classes(one) for one in ABOVE[id(node)])


def test_the_page_is_vietnamese_and_named_ucpe() -> None:
    assert '<html lang="vi">' in HTML and "<title>UCPE</title>" in HTML
    tagline = "Theo dõi thị trường. Chỉ để phân tích."
    assert _text(BY_ID["brand"]) == f"UCPE{tagline}"
    assert HTML.count(tagline) == 2, "the sign-in card and the header"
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
    """A page text either has a Vietnamese letter in it, or is on this short list. (A drawing's
    signs are no text, and the word on the paste box's frame is hidden from a screen reader.)"""

    allowed = {"UCPE", "Coin", "radar", "Copyright © 2026 by Kha"}
    vietnamese = re.compile(r"[àáâãèéêìíòóôõùúýăđĩũơưạ-ỹ]", re.IGNORECASE)
    seen = 0
    for node, above in ELEMENTS:
        chain = (*above, node)
        if any(one["attrs"].get("id") == "devPanel" or one["tag"] == "svg" for one in chain):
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
    assert [(one["attrs"]["data-tab"], _text(one)) for one in buttons] == TABS
    assert all(one["tag"] == "button" and one["attrs"]["type"] == "button" for one in buttons)
    assert [one["attrs"].get("aria-current") for one in buttons] == ["page", *[None] * 4]
    for one in buttons:
        icon, label = (child for child in one["children"] if isinstance(child, dict))
        assert icon["tag"] == "svg" and icon["attrs"]["class"] == "tab-icon"
        assert icon["attrs"]["aria-hidden"] == "true" and label["tag"] == "span"


def test_the_open_tab_is_marked_and_is_the_batch_again_after_a_sign_out() -> None:
    result = run_page(
        """
  serve = () => ({ status: 200, body: {} });
  await fire($("#loginForm"), "submit");
  const tabs = $("nav").querySelectorAll(".tab");
  const see = () => ({
    current: tabs.filter((one) => one.getAttribute("aria-current") === "page").map((one) =>
      one.dataset.tab),
    active: tabs.filter((one) => one.classList.contains("active")).map((one) => one.dataset.tab),
    panels: tabs.map((one) => one.dataset.tab).filter((name) => !hidden(`#${name}Panel`)),
  });
  const out = [see()];
  for (const tab of tabs) { await fire(tab, "click"); out.push(see()); }
  await fire($("#logoutButton"), "click");
  out.push(see());
  return out;
"""
    )
    opened = ["batch", *(name for name, _ in TABS), "batch"]
    assert result == [{"current": [name], "active": [name], "panels": [name]} for name in opened]


def test_the_choices_read_plainly_and_send_what_they_always_sent() -> None:
    selects = [node for node, _ in ELEMENTS if node["tag"] == "select"]

    def options(node: dict) -> list[tuple[str | None, str, bool]]:
        found = (one for one in node["children"] if isinstance(one, dict))
        return [
            (one["attrs"].get("value"), _text(one), "selected" in one["attrs"]) for one in found
        ]

    named: dict[str, list] = {}
    for node in selects:
        if "name" in node["attrs"]:
            named.setdefault(node["attrs"]["name"], []).append(options(node))
    long = [("METRICS_ONLY", "Không đọc tin tức", False), ("NEWS_ADDON", "Có đọc tin tức", False)]
    # Beside the frame choice in the narrow batch form: the label "Tin tức" stands above it.
    short = [("METRICS_ONLY", "Không đọc", False), ("NEWS_ADDON", "Có đọc", False)]
    assert named["analysis_mode"] == [long, short, long]
    assert named["timeframe"] == [
        [
            ("15m", "15 phút (15m)", False),
            ("1H", "1 giờ (1H)", False),
            ("4H", "4 giờ (4H)", True),
            ("1D", "1 ngày (1D)", False),
            ("1W", "1 tuần (1W)", False),
            ("1M", "1 tháng (1M)", False),
        ]
    ]


def test_dev_mode_stays_technical_and_carries_the_build() -> None:
    dev = BY_ID["devPanel"]
    assert "data-keep-text" in dev["attrs"] and dev["attrs"]["lang"] == "en"
    assert "Dev Mode is disabled in this deployment." in _text(dev)
    marked = [above for node, above in ELEMENTS if "data-build-fingerprint" in node["attrs"]]
    assert len(marked) == 1 and dev in marked[0], "the build is Dev Mode's, not the header's"
    # What storage said and the last refresh stay where they were.
    for name in ("persistenceStatusBadge", "lastRefreshed"):
        above = next(above for node, above in ELEMENTS if node is BY_ID[name])
        assert any(one["attrs"].get("class") == "shell-status-bar" for one in above)


def test_the_page_keeps_to_the_content_security_policy() -> None:
    """Self only: no inline script or style, no handler attribute, no outside resource."""

    for node, _ in ELEMENTS:
        assert node["tag"] != "style" and "style" not in node["attrs"], node["tag"]
        assert not [name for name in node["attrs"] if name.startswith("on")], node["tag"]
        assert not any("data:" in value for value in node["attrs"].values()), node["tag"]
        for name in ("src", "href"):
            value = node["attrs"].get(name)
            own = "#" if node["tag"] == "use" else r"/(?!/)"
            assert value is None or re.match(own, value), value
        if node["tag"] == "script":
            assert node["attrs"]["src"].startswith("/app.js?v=") and not _text(node)


def test_the_sign_in_card_is_a_real_form_and_the_seal_stands_there_only() -> None:
    form = BY_ID["loginForm"]
    code = BY_ID["accessCode"]
    assert BY_ID["loginPanel"] in ABOVE[id(form)] and _inside(form, "gate-card")
    assert form in ABOVE[id(code)] and _inside(code, "prompt")
    assert (code["attrs"]["type"], code["attrs"]["autocomplete"]) == (
        "password",
        "current-password",
    )
    label = next(node for node, _ in ELEMENTS if node["attrs"].get("for") == "accessCode")
    assert _text(label) == "Mã vào app"
    seals = [node for node, _ in ELEMENTS if "seal" in _classes(node)]
    assert len(seals) == 1 and BY_ID["loginPanel"] in ABOVE[id(seals[0])]
    assert seals[0]["attrs"]["aria-hidden"] == "true"
    # The wish is on the sign-in card alone: never beside a result, so app.js never writes it.
    assert HTML.count("Phát tài") == HTML.count("Phát lộc") == 1
    assert "Phát tài" not in APP.read_text(encoding="utf-8")


def test_the_banner_stands_directly_under_the_header_on_every_tab() -> None:
    workspace = [one for one in BY_ID["workspace"]["children"] if isinstance(one, dict)]
    assert [one["tag"] for one in workspace] == ["header", "div"]
    shell = [one for one in workspace[1]["children"] if isinstance(one, dict)]
    shown = [one for one in shell if "visually-hidden" not in _classes(one)]
    assert shown[0] is BY_ID["heuristicBanner"]
    assert "shell-status-bar" in _classes(shown[1])
    assert BY_ID["sessionStatus"] in [node for node, above in ELEMENTS if shown[1] in above]
    # Outside every panel, so that no tab hides it.
    panels = [f"{name}Panel" for name, _ in TABS]
    assert not any(BY_ID[name] in ABOVE[id(BY_ID["heuristicBanner"])] for name in panels)
    assert all(BY_ID[name] in shown for name in panels)


def test_every_button_is_a_gold_bar_a_ghost_or_one_of_the_few_of_its_own() -> None:
    gold, own = set(), set()
    for node, _ in ELEMENTS:
        if node["tag"] != "button":
            continue
        kinds = [name for name in ("gold-bar", "ghost") if name in _classes(node)]
        if "tab" in _classes(node):
            assert kinds == []
        elif node["attrs"].get("id") in ("brand", "rainSwitch"):
            own.add(node["attrs"]["id"])
            assert kinds == []
        else:
            assert len(kinds) == 1, node["attrs"]
            if kinds == ["gold-bar"]:
                gold.add(_text(node))
    assert own == {"brand", "rainSwitch"}
    assert gold == {"Vào app", "Phân tích"}


def test_a_panel_waits_behind_the_mark_and_a_result_stands_in_a_frame() -> None:
    for name in ("singleLoading", "batchLoading", "watchlistLoading"):
        first = next(one for one in BY_ID[name]["children"] if isinstance(one, dict))
        assert first["tag"] == "svg" and "mark" in _classes(first), name
    assert _inside(BY_ID["radarText"], "term") and _inside(BY_ID["batchForm"], "side")
    assert _inside(BY_ID["batchResult"], "main-col") and _inside(BY_ID["batchResult"], "cols")
    for name in ("radarText", "singleForm", "watchlistList", "recentList", "devResult"):
        assert _inside(BY_ID[name], "note-frame"), name
    # Results bring frames of their own: they do not stand in another one.
    for name in ("batchResult", "singleResult", "watchlistResult", "detailPanel"):
        assert not _inside(BY_ID[name], "note-frame"), name
    payload = goldens._analysis()
    framed = run_page(
        """
  const frames = (nodes) => nodes.map((one) => one.classList.contains("note-frame"));
  const cards = [horizonCard(payload), overviewCard(payload), loadingCard("4H"),
    errorCard("4H", new Error("x"))];
  renderBatchFailure($("#batchResult"), "x");
  cards.push($("#batchResult").children[0]);
  renderResults($("#batchResult"), [], [], [{ status: "ERROR" }]);
  cards.push($("#batchResult").children[0]);
  cards.push($("#compareTemplate").content.firstElementChild);
  renderStructuredDetail(payload, payload.detail_view);
  const detail = frames(detailPanel.children);
  renderDetailUnavailable(payload);
  return { cards: frames(cards), detail, unavailable: frames(detailPanel.children) };
""",
        payload=payload,
    )
    assert framed["cards"] == [True] * 7
    # The first screen and the old figures stand in frames; the closed fold is not one of them.
    assert framed["detail"] == [True, True, False] and framed["unavailable"] == [True]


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
    assert metas["theme-color"] == "#03150f" and "viewport-fit=cover" in metas["viewport"]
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

    combined = " ".join((HTML + APP.read_text(encoding="utf-8")).lower().split())
    # The one sentence that says it, to deny it (the comparison table's note).
    denial = "bảng này không nói nên mua coin nào."
    assert combined.count(denial) == 1
    combined = combined.replace(denial, "")
    for phrase in (
        *("mua ngay", "bán ngay", "nên mua", "nên bán", "chắc chắn lãi", "chắc chắn có lãi"),
        *("đảm bảo có lãi", "bảo đảm có lãi", "cam kết lãi", "lệnh an toàn", "coin an toàn"),
        *("tốt nhất để mua", "đáng mua", "sắp tăng", "sắp giảm", "tỷ lệ thắng"),
    ):
        assert phrase not in combined, phrase


# ---- a batch on a phone

# Where things stand: the header, the tab bar (in the header, or at the bottom on a phone), and the
# element that is brought up, each as [top, bottom] on a page of `height`.
_PLACES = """
window.innerHeight = height;
if (calm !== null) window.matchMedia = (query) => ({ matches: calm && query.includes("reduce") });
const moved = [];
FakeElement.prototype.getBoundingClientRect = function () {
  const [top, bottom] = places[this.className.split(" ")[0]] || places[this.attributes.id];
  return { top, bottom, left: 0, width: 0, height: bottom - top };
};
FakeElement.prototype.scrollIntoView = function (how) { moved.push([this.attributes.id, how]); };
"""
PHONE = {"topbar": [0, 60], "tabs": [768, 844]}
COMPUTER = {"topbar": [0, 68], "tabs": [10, 58]}


def _batch_moves(top: int, *, phone: bool, status: int = 200, calm: bool | None = False) -> list:
    places = {**(PHONE if phone else COMPUTER)}
    places |= dict.fromkeys(("loading", "result-grid"), [top, top + 300])
    return run_page(
        """
  serve = () => ({ status, body: { results: [], errors: [], items: [] } });
  await type("#radarText", "A/USDT");
  moved.length = 0;
  await fire($("#batchForm"), "submit");
  return moved;
""",
        before=_PLACES,
        places=places,
        height=844,
        status=status,
        calm=calm,
    )


@pytest.mark.parametrize("status", [200, 500])
@pytest.mark.parametrize(
    ("top", "phone"),
    [
        *((844, True), (1900, True), (780, True), (-400, True), (30, True)),
        *((120, True), (413, True), (700, True), (456, False), (1200, False)),
    ],
)
def test_a_batch_out_of_sight_or_low_on_the_screen_is_brought_up(
    top: int, phone: bool, status: int
) -> None:
    """For its progress and for its answer. Below the page's end, behind the tab bar, above the
    page, behind the header; on a phone wherever it does not begin right under the header (60), and
    on a computer from the middle of the window down (68 to 844)."""

    how = {"behavior": "smooth", "block": "start"}
    assert _batch_moves(top, phone=phone, status=status) == [
        ["batchLoading", how],
        ["batchResult", how],
    ]


@pytest.mark.parametrize(("top", "phone"), [(60, True), (119, True), (218, False), (455, False)])
def test_nothing_moves_where_the_batch_can_be_read_already(top: int, phone: bool) -> None:
    assert _batch_moves(top, phone=phone) == []


def test_it_moves_at_once_for_a_person_who_asked_for_less_motion() -> None:
    for calm, behavior in ((True, "auto"), (None, "smooth")):
        moves = _batch_moves(1900, phone=True, calm=calm)
        assert [how["behavior"] for _, how in moves] == [behavior] * 2


CHIPS_LOW = {"coin-chips": [900, 940]}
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
        places={**(PHONE if phone else COMPUTER), **CHIPS_LOW},
        height=844,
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
    brought = [[["coinChips", UP]], False, coins]
    still = [[], True, coins]
    assert result == ([brought] * 2 if phone else [still] * 2) + [still] * 5


def test_coins_that_stand_under_the_header_already_do_not_move() -> None:
    result = run_page(
        _PASTES,
        before=_PLACES,
        places={**PHONE, "coin-chips": [90, 130]},
        height=844,
        calm=False,
        pastes=[("STRK/USDT", {"inputType": "insertFromPaste"})],
    )
    assert result == [[[], False, ["STRK"]]], "the keyboard is closed all the same"


@pytest.mark.parametrize("phone", [True, False])
@pytest.mark.parametrize("link", [{"address": "?coins=STRK"}, {"fragment": "#coins=STRK"}])
def test_an_addresss_coins_are_brought_up_once_after_the_sign_in(link: dict, phone: bool) -> None:
    result = run_page(
        """
  const out = [moved.splice(0).map(([id]) => id)];
  const signIn = async () => {
    serve = () => ({ status: 200, body: {} });
    await fire($("#loginForm"), "submit");
    out.push(moved.splice(0).map(([id]) => id));
  };
  await signIn();
  await fire($("#logoutButton"), "click");
  await signIn();
  // A second link while the page is open brings its own coins up.
  await openLink("#coins=HOME");
  out.push(moved.splice(0).map(([id]) => id), chips());
  await openLink("#coins=");
  out.push(moved.splice(0).map(([id]) => id));
  return out;
""",
        before=_PLACES,
        places={**(PHONE if phone else COMPUTER), **CHIPS_LOW},
        height=844,
        calm=False,
        **link,
    )
    once = ["coinChips"] if phone else []
    # A part after # that names no coin: what `?coins=` says stands again, where there is one.
    back = once if "address" in link else []
    assert result == [[], once, [], once, ["HOME"], back]


@pytest.mark.parametrize("phone", [True, False])
def test_they_are_brought_up_at_once_where_the_session_is_still_open(phone: bool) -> None:
    result = run_page(
        "return [moved.map(([id]) => id), chips(), analyses().length];",
        before=_PLACES + "serve = () => ({ status: 200, body: {} });",
        places={**(PHONE if phone else COMPUTER), **CHIPS_LOW},
        height=844,
        calm=False,
        fragment="#coins=STRK,HOME",
    )
    assert result == [["coinChips"] if phone else [], ["STRK", "HOME"], 0]


def test_an_address_without_a_coin_moves_nothing() -> None:
    result = run_page(
        """
  serve = () => ({ status: 200, body: {} });
  await fire($("#loginForm"), "submit");
  return moved;
""",
        before=_PLACES,
        places={**PHONE, **CHIPS_LOW},
        height=844,
        calm=False,
        address="?coins=$$",
        fragment="#coins=%E0%A4%A",
    )
    assert result == []


def test_the_repeat_button_waits_for_the_tabs_own_result() -> None:
    """On the real page: not on "Nhiều coin" or "Một coin" before that tab shows a result; an
    answer without one analysis is none; and a sign-out takes it away again."""

    payload = goldens._analysis()
    result = run_page(
        """
  const tabs = Object.fromEntries($("nav").querySelectorAll(".tab").map((one) =>
    [one.dataset.tab, one]));
  const see = async () => {
    const seen = {};
    for (const [name, tab] of Object.entries(tabs)) {
      await fire(tab, "click");
      seen[name] = !hidden("#refreshButton");
    }
    await fire(tabs.batch, "click");
    return seen;
  };
  let results = [];
  serve = (path) => ({ status: 200, body: path === "/v1/analyze_batch"
    ? { results, errors: [], items: [] } : path === "/v1/analyze" ? payload : {} });
  await fire($("#loginForm"), "submit");
  const out = { first: await see() };
  await type("#radarText", "BTC/USDT");
  await fire($("#batchForm"), "submit");
  out.nothingAnalysed = await see();
  results = [payload];
  await fire($("#batchForm"), "submit");
  out.batch = await see();
  await fire($("#singleForm"), "submit");
  out.both = await see();
  await fire($("#logoutButton"), "click");
  await fire($("#loginForm"), "submit");
  out.signedInAgain = await see();
  return out;
""",
        payload=payload,
    )

    def shown(**here: bool) -> dict[str, bool]:
        others = dict.fromkeys(("watchlist", "recent", "dev"), True)
        return {"batch": False, "single": False, **others, **here}

    assert result == {
        "first": shown(),
        "nothingAnalysed": shown(),
        "batch": shown(batch=True),
        "both": shown(batch=True, single=True),
        "signedInAgain": shown(),
    }


# ---- one press, one run

_RUNS = r"""
  // Every analysis waits until it is let go, with the answer given then.
  let waiting = [];
  const sent = () => analyses().filter((one) => one.method === "POST").length;
  serve = (path) => path.startsWith("/v1/analyze") ? new Promise((done) => waiting.push(done))
    : { status: 200, body: path === "/v1/watchlist"
      ? { symbols: ["BTC/USDT"], persistence_status: "OK" } : {} };
  const letGo = async (reply) => {
    for (const done of waiting.splice(0)) done(reply);
    await settle();
  };
  const tabs = $("nav").querySelectorAll(".tab");
  const presses = {
    batch: () => fire($("#batchForm"), "submit"),
    single: () => fire($("#singleForm"), "submit"),
    watchlist: () => fire($("#watchlistList").querySelector(".watchlist-symbol"), "click"),
  };
  const buttons = () => [
    [Boolean($("#batchSubmit").disabled), shownText("#batchSubmit")],
    Boolean($("#singleForm button").disabled),
  ];
  await fire($("#loginForm"), "submit");
  await fire(tabs[2], "click");
  await type("#radarText", "STRK/USDT HOME/USDT");
"""
ANSWERED = {"status": 200, "body": {"results": [], "errors": [], "items": []}}


@pytest.mark.parametrize(("first", "posts"), [("batch", 1), ("single", 6), ("watchlist", 6)])
@pytest.mark.parametrize("reply", [ANSWERED, {"status": 500, "body": {}}, None])
def test_a_second_press_while_an_analysis_runs_starts_nothing(
    first: str, posts: int, reply: dict | None
) -> None:
    """A double tap on a phone sent two batches, and both were stored. Whatever the outcome (an
    answer, a refusal, no network), the buttons are right again and the next press runs."""

    result = run_page(
        _RUNS
        + """
  void presses[first]();
  void presses[first]();
  await settle();
  const out = { twice: sent(), running: buttons() };
  for (const press of Object.values(presses)) { void press(); await settle(); }
  out.others = sent();
  // The list may change meanwhile: the button's words follow, and it stays shut.
  await type("#radarText", "SOL/USDT");
  out.changed = buttons();
  await letGo(reply);
  out.over = buttons();
  void presses[first]();
  await settle();
  out.again = sent();
  await letGo(reply);
  await type("#radarText", "STRK/USDT");
  await fire($("#coinChips").querySelector(".coin-remove"), "click");
  out.emptied = buttons();
  return out;
""",
        first=first,
        reply=reply,
    )
    assert result == {
        "twice": posts,
        "running": [[True, "Phân tích 2 coin"], True],
        "others": posts,
        "changed": [[True, "Phân tích 1 coin"], True],
        "over": [[False, "Phân tích 1 coin"], False],
        "again": 2 * posts,
        "emptied": [[True, "Phân tích"], False],
    }


@pytest.mark.parametrize("ending", ["sign-out", "expired"])
def test_the_next_sign_in_is_not_kept_waiting_by_the_last_ones_analysis(ending: str) -> None:
    """Signed out, or the session expired, while an analysis still runs: its answer may take
    minutes on a dead connection, and the next session's buttons do not wait for it."""

    result = run_page(
        _RUNS
        + """
  void presses.batch();
  await settle();
  const out = { running: buttons() };
  if (ending === "expired") handleSessionExpired(sessionGeneration);
  else await fire($("#logoutButton"), "click");
  out.after = buttons();
  await fire($("#loginForm"), "submit");
  out.signedInAgain = buttons();
  void presses.batch();
  await settle();
  out.sent = sent();
  await letGo(reply);
  return out;
""",
        ending=ending,
        reply=ANSWERED,
    )
    free = [[False, "Phân tích 2 coin"], False]
    assert result["running"] == [[True, "Phân tích 2 coin"], True]
    assert result["after"] == result["signedInAgain"] == free
    assert result["sent"] == 2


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
  await fire($("#batchForm"), "submit");
  out.batch = shownText("#batchResult");
  await fire($("#singleForm"), "submit");
  out.single = $("#singleResult").querySelectorAll(".error-card").map((one) =>
    one.querySelector("p").textContent);
  await fire($("nav").querySelectorAll(".tab")[3], "click");
  out.history = shownText("#recentStatus");
  await fire($("nav").querySelectorAll(".tab")[2], "click");
  out.watchlistLoad = $("#watchlistStatus").getAttribute("title") ?? $("#watchlistStatus").title;
  await fire($("#watchlistForm"), "submit");
  out.watchlistChange = shownText("#watchlistStatus");
  await fire($("#logoutButton"), "click");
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
        "batch": UNREACHED,
        "single": [UNREACHED] * 6,
        "history": f"Không tải được lịch sử: {UNREACHED}",
        "watchlistLoad": UNREACHED,
        "watchlistChange": f"Chưa lưu được danh sách theo dõi. {UNREACHED}",
    }
    for text in ("Failed to fetch", "Load failed", "Unable to reach"):
        assert text not in page


def test_a_refused_watchlist_entry_says_what_is_wrong_with_it() -> None:
    result = run_page(
        """
  serve = () => ({ status: 200, body: {} });
  await fire($("#loginForm"), "submit");
  await fire($("nav").querySelectorAll(".tab")[2], "click");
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


def test_a_batch_without_a_coin_brings_its_message_up() -> None:
    moves = run_page(
        "await runBatchAnalysis({ symbols: [] }); return moved.map(([id]) => id);",
        before=_PLACES,
        places={**PHONE, "loading": [900, 1000], "result-grid": [900, 1000]},
        height=844,
        calm=False,
    )
    assert moves == ["batchResult"]


# ---- what a detail opens on

_DETAIL = r"""
  // The texts of the panel that stand open, and those behind the technical fold.
  const panel = async (payload, detail) => {
    renderStructuredDetail(payload, detail);
    await settle();
    const folds = detailPanel.querySelectorAll(".technical-details");
    const heads = (node) => node.children.filter((one) => one.tagName === "SECTION")
      .map((one) => one.children[0].textContent);
    return {
      folds: folds.length,
      closed: folds.every((one) => one.tagName === "DETAILS" && !one.open &&
        one.getAttribute("open") === null),
      last: !folds.length || detailPanel.children.at(-1) === folds[0],
      summary: folds.map((one) => one.children[0].textContent),
      open: heads(detailPanel),
      inside: folds.flatMap(heads),
      outside: visibleTexts(detailPanel, ["technical-details"]),
    };
  };
"""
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


@pytest.fixture(scope="module")
def details() -> dict[str, Any]:
    with pytest.MonkeyPatch.context() as patch:
        _setup(patch)
        served = _analyze(symbol="BTC")
        plain = _analyze(symbol="XRP")
    reopened = goldens._reopened(goldens._analysis())
    return run_page(
        _DETAIL
        + """
  const out = {};
  for (const [name, [payload, detail]] of Object.entries(cases)) {
    out[name] = await panel(payload, detail);
  }
  return out;
""",
        cases={
            "live": [plain, plain["detail_view"]],
            "served": [served, served["detail_view"]],
            "reopened": [reopened["row"], reopened["detail"]],
            "legacy": [harness._without(plain, "first_screen"), plain["detail_view"]],
            "claim": [harness._analysis("1H", claim=True), {}],
        },
    ) | {"display": served["reference_state"]["display"]}


def test_a_live_detail_opens_on_the_first_screen_and_folds_the_rest(details: dict) -> None:
    for name, inside in (
        ("live", ["Decision view", "Decision", "Model Quality", *TECHNICAL]),
        ("served", ["Decision view", "Decision", *TECHNICAL]),
    ):
        shown = details[name]
        assert shown["folds"] == 1 and shown["closed"] and shown["last"], name
        assert shown["summary"] == [FOLD] and shown["inside"] == inside, name
    assert details["live"]["open"] == ["XRP/USDT · 4H", "Con số cũ, chỉ để tham khảo"]
    assert details["served"]["open"] == ["BTC/USDT · 4H"]


def test_a_served_reference_is_readable_without_opening_the_fold(details: dict) -> None:
    lines = [text for key, text in details["display"].items() if key != "history_line"]
    outside = details["served"]["outside"]
    at = outside.index(lines[0])
    assert outside[at : at + len(lines)] == lines and at + len(lines) == len(outside)
    assert lines[0] not in details["live"]["outside"]


def test_a_reopened_run_opens_on_its_own_block(details: dict) -> None:
    shown = details["reopened"]
    assert shown["folds"] == 1 and shown["closed"] and shown["last"]
    assert shown["open"] == ["Saved analysis"]
    assert shown["inside"] == ["Model Quality", *TECHNICAL]


def test_a_panel_without_a_plain_section_never_opens_on_a_closed_fold_alone(details: dict) -> None:
    for name in ("legacy", "claim"):
        shown = details[name]
        assert shown["folds"] == 0, name
        assert shown["open"][0] == "Decision view" and shown["open"][-1] == TECHNICAL[-1], name


def test_the_folded_storage_row_still_gets_its_receipt() -> None:
    payload = goldens._analysis(storage="OK")
    result = run_page(
        """
  serve = (path) => path.startsWith("/v1/analyze/receipt/") ? { status: 200, body: {
    schema_version: "save_receipt.v1", run_id: payload.run_id, state: "SAVED" } } : undefined;
  renderStructuredDetail(payload, payload.detail_view);
  await settle();
  const cell = detailPanel.querySelector("[data-save-receipt]");
  const asked = analyses().length;
  hideDetail();
  return [cell.closest(".technical-details") !== null, cell.textContent, asked];
""",
        payload=payload,
    )
    assert result == [True, "Saved to Recent Analysis history", 1]


def test_a_coins_name_is_marked_wherever_it_stands_alone() -> None:
    """A coin can be called DATA or BLOCK: its name is never looked up in the table. A heading that
    says more than the name is, so it is not marked."""

    payload = goldens._analysis()
    result = run_page(
        """
  VI_TEXTS["DATA"] = "dịch sai";
  VI_TEXTS["Symbol unavailable"] = "dịch được";
  VI_TEXTS["All symbols"] = "dịch được";
  const run = { symbol: "DATA", analysis_mode: "METRICS_ONLY", as_of_utc: null };
  populateRecentFilters([run]);
  renderRecentRuns([run, { ...run, symbol: "" }], "persistence");
  renderWatchlist(["DATA"], "OK");
  payload.normalized_symbol = "DATA";
  const card = horizonCard(payload);
  $("#singleResult").replaceChildren(card);
  await settle();
  return {
    recent: $("#recentList").querySelectorAll("strong").map((one) => one.textContent),
    filter: $("#recentSymbolFilter").querySelectorAll("option").map((one) => one.textContent),
    watchlist: $("#watchlistList").querySelector(".watchlist-symbol").textContent,
    card: card.querySelector("header").querySelectorAll("p").map((one) => [one.textContent,
      one.getAttribute("data-keep-text")]),
    heading: overviewCard(payload).querySelector("h2").getAttribute("data-keep-text"),
  };
""",
        payload=payload,
        observed=True,
    )
    assert result == {
        "recent": ["DATA", "dịch được"],
        "filter": ["dịch được", "DATA"],
        "watchlist": "DATA",
        "card": [["DATA", ""]],
        "heading": None,
    }
