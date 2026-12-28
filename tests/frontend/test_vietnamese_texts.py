"""The page in Vietnamese: one table in app.js, applied to what is on the page.

app.js's own sentences and the backend's stay English in the code and in the JSON; only the text
nodes and the labels a person reads are replaced. These tests are of the lookup and of where on the
page it applies; the entries they use are the test's own, added to the table as it runs. The words
of the real table are test_vietnamese_text_table.py's.
"""

from __future__ import annotations

import pytest
from app_source import app_code
from page_stand_in import run_page

SOURCE = app_code()

# Entries of the test's own, under words no screen uses.
ENTRIES = r"""
VI_TEXTS["zz hello"] = "zz xin chào";
VI_TEXTS["zz empty"] = "";
VI_TEXTS["zz not text"] = 4;
VI_TEXTS["zz both"] = "zz chữ trước";
VI_PATTERNS.unshift(
  [/^zz both$/, () => "zz mẫu"],
  [/^zz (\d+) coins of (.+)$/, (m) => `zz ${m[1]} coin của ${m[2]}`],
  [/^zz blank .*$/, () => " "],
);
"""


def test_a_text_is_found_whole_then_by_pattern_and_an_unknown_one_stays() -> None:
    cases = {
        "zz hello": "zz xin chào",
        "zz 3 coins of BTC/USDT": "zz 3 coin của BTC/USDT",
        # A value in it is copied as it stands.
        "zz 03 coins of 0,40% (UTC+07)": "zz 03 coin của 0,40% (UTC+07)",
        "zz both": "zz chữ trước",
        # The outer whitespace is the page's, and stays.
        "\n   zz hello  ": "\n   zz xin chào  ",
        # Unknown, or an entry that gives no words: never a blank.
        "zz hello there": None,
        "say zz 3 coins of BTC": None,
        "ZZ HELLO": None,
        "zz empty": None,
        "zz not text": None,
        "zz blank one": None,
        "": None,
        "  \n ": None,
        # Names every object has are not entries.
        "constructor": None,
        "toString": None,
        "__proto__": None,
    }
    shown = run_page(
        ENTRIES + "return [...cases.map(vietnameseText), vietnameseText(null)];", cases=[*cases]
    )
    assert shown == [*cases.values(), None]


_TREE = (
    ENTRIES
    + r"""
  const element = (tag, attributes = {}, ...children) => {
    const node = document.createElement(tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    node.append(...children);
    return node;
  };
  const dump = (node) => node.nodeType === 3 ? node.data : [
    node.tagName.toLowerCase(), { ...node.attributes }, ...node.childNodes.map(dump),
  ];
  const HI = "zz hello";
"""
)


def test_texts_and_labels_are_translated_and_what_must_stay_is_left_alone() -> None:
    result = run_page(
        _TREE
        + """
  const labels = { "aria-label": HI, title: HI, placeholder: HI, value: HI, "data-x": HI };
  const tree = element("div", labels,
    " zz hello ", element("p", {}, "zz 2 coins of A", element("b", {}, "unknown words")),
    element("pre", { title: HI }, HI), element("script", {}, HI), element("style", {}, HI),
    element("textarea", { placeholder: HI }, HI), element("input", { "aria-label": HI }),
    element("section", { "data-keep-text": "", title: HI }, element("p", { title: HI }, HI)),
    element("section", { id: "devPanel" }, element("p", {}, HI)),
    element("option", { value: "zz hello" }, HI),
  );
  showVietnamese(tree);
  const once = dump(tree);
  showVietnamese(tree);
  return { once, same: JSON.stringify(dump(tree)) === JSON.stringify(once) };
"""
    )
    hi, vi = "zz hello", "zz xin chào"
    assert result["same"] is True
    assert result["once"] == [
        "div",
        {"aria-label": vi, "title": vi, "placeholder": vi, "value": hi, "data-x": hi},
        f" {vi} ",
        ["p", {}, "zz 2 coin của A", ["b", {}, "unknown words"]],
        ["pre", {"title": hi}, hi],
        ["script", {}, hi],
        ["style", {}, hi],
        # What a person types is theirs; the field's own label is the page's.
        ["textarea", {"placeholder": vi}, hi],
        ["input", {"aria-label": vi}],
        ["section", {"data-keep-text": "", "title": hi}, ["p", {"title": hi}, hi]],
        ["section", {"id": "devPanel"}, ["p", {}, hi]],
        ["option", {"value": hi}, vi],
    ]


def test_a_node_alone_and_a_node_inside_what_must_stay() -> None:
    """The observer hands over single nodes: a text node, or an element under a kept one."""

    result = run_page(
        _TREE
        + """
  const shown = (parent, node) => { parent.append(node); showVietnamese(node); return dump(node); };
  const text = () => document.createTextNode?.(HI) ?? element("p", {}, HI).childNodes[0];
  const out = [
    shown(element("p"), text()),
    shown(element("pre"), text()),
    shown(element("textarea"), text()),
    shown(element("li", { "data-keep-text": "" }), element("b", { title: HI }, HI)),
    shown($("#devPanel"), element("p", {}, HI)),
    shown($("#devResult"), element("p", {}, HI)),
  ];
  showVietnamese(null);
  return out;
"""
    )
    hi, vi = "zz hello", "zz xin chào"
    kept = ["p", {}, hi]
    assert result == [vi, hi, hi, ["b", {"title": hi}, hi], kept, kept]


def test_what_the_page_writes_later_is_translated_by_the_observer() -> None:
    """A text that is added, rewritten in place or replaced, and a tooltip set with it. The page's
    own rewrite is not read again: one callback for each change, and then nothing."""

    result = run_page(
        _TREE
        + """
  const watcher = observers[0];
  const calls = async (change) => {
    const before = watcher.calls;
    change();
    await settle();
    return watcher.calls - before;
  };
  const status = $("#watchlistStatus");
  const out = { observers: observers.length, root: watcher.root === document.body };
  out.options = watcher.options;
  out.added = [await calls(() => { status.textContent = HI; status.title = "x";
    status.setAttribute("title", HI); }), status.textContent, status.getAttribute("title")];
  const node = status.childNodes[0];
  out.rewritten = [await calls(() => { node.data = "zz 9 coins of B"; }), status.textContent];
  out.devMode = [await calls(() => { $("#devResult").textContent = HI; }), shownText("#devResult")];
  out.coin = [await calls(() => setBatchCoins(["DATA"])), chips()];
  out.idle = await calls(() => {});
  return out;
""",
        observed=True,
    )
    assert result == {
        "observers": 1,
        "root": True,
        "options": {"childList": True, "characterData": True, "subtree": True},
        "added": [1, "zz xin chào", "zz xin chào"],
        "rewritten": [1, "zz 9 coin của B"],
        "devMode": [1, "zz hello"],
        "coin": [1, ["DATA"]],
        "idle": 0,
    }


def test_without_an_observer_or_a_body_nothing_is_watched_and_the_page_still_starts() -> None:
    # The page of this test has no MutationObserver: app.js started on it.
    assert run_page("return [observers.length, shownText('#sessionStatus')];") == [
        0,
        "Chưa đăng nhập",
    ]
    assert run_page(
        "document.body = null; watchVietnamese(); return observers.length;", observed=True
    ) == 1, "the one of the start, and no second one"


def test_the_watch_starts_before_the_first_render() -> None:
    boot = SOURCE[SOURCE.rindex("\nwatchVietnamese();") :]
    assert SOURCE.count("\nwatchVietnamese();") == 1
    assert boot.index("watchVietnamese();") < boot.index("setBatchCoins(")
    assert boot.index("setBatchCoins(") < boot.index("renderTimeframePlaceholders(singleResult);")


@pytest.mark.parametrize(
    ("selector", "english"),
    [
        ("#sessionStatus", "Locked"),
        ("#persistenceStatusBadge", "Storage, last checked: Storage status unknown"),
        ("#lastRefreshed", "last refreshed: never"),
        ("#refreshButton", "Re-analyze"),
        ("#recentStatus", "Recent analyses not loaded yet."),
        ("#recentSymbolFilter", "All symbols"),
        ("#recentTimeframeFilter", "All timeframes"),
        ("#recentModeFilter", "All modes"),
        (".heat-label", "Signal heat — not risk"),
    ],
)
def test_index_html_reads_as_the_page_does_after_a_sign_out(selector: str, english: str) -> None:
    """index.html's first text and the text app.js later writes in its place are one sentence: the
    page never changes its words by being used."""

    assert f'"{english}"' in SOURCE or english.startswith("Storage, last checked")
    written, translated = run_page(
        """
  const first = build(indexTree).querySelector(selector).textContent.replace(/\\s+/g, " ").trim();
  return [first, vietnameseText(english)];
""",
        selector=selector,
        english=english,
    )
    assert written == translated


def test_the_page_after_signing_out_reads_as_it_first_did() -> None:
    """End to end, with the observer: the words of the page before sign-in, and after a sign-out."""

    parts = (
        "#sessionStatus",
        "#persistenceStatusBadge",
        "#lastRefreshed",
        "#refreshButton",
        "#recentStatus",
        "nav",
    )
    result = run_page(
        """
  const read = () => parts.map(shownText);
  const first = read();
  serve = (path) => ({ status: 200, body: path === "/v1/system_status"
    ? { system: { persistence_status: "OK" } } : {} });
  $("#accessCode").value = "test";
  await fire($("#loginForm"), "submit");
  const signedIn = [hidden("#workspace"), hidden("#loginPanel"), shownText("#sessionStatus")];
  await fire($("#logoutButton"), "click");
  return { first, signedIn, last: read(), out: hidden("#workspace") };
""",
        observed=True,
        parts=parts,
    )
    assert result["signedIn"] == [False, True, "Đã đăng nhập"]
    assert result["out"] is True and result["last"] == result["first"]
