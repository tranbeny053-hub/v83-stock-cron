"""The whole page under Node: the real index.html as a DOM, the real app.js running on it.

test_accepted_state_rendering.py's DOM stand-in makes up an element for any selector it is asked
for, which is enough to render a card. The tests of the page itself (its tabs, its forms, what a
paste or the address does, the Vietnamese texts) need index.html's own elements: this parses the
file and adds to that stand-in what a page has: events that bubble, forms, compound selectors, text
nodes, and a mutation observer that reports in a microtask, as a browser's does.

It is a stand-in, not a browser. Everything app.js sends is recorded in `requests`; nothing answers
but what a scenario serves.
"""

from __future__ import annotations

import json
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import test_accepted_state_rendering as harness

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "frontend" / "index.html"
APP = ROOT / "frontend" / "app.js"
VOID = {"meta", "link", "input", "br", "img", "hr"}


class _Tree(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root: dict[str, Any] = {"tag": "document", "attrs": {}, "children": []}
        self.open = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = {"tag": tag, "attrs": {k: v or "" for k, v in attrs}, "children": []}
        self.open[-1]["children"].append(node)
        if tag not in VOID:
            self.open.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.open.pop()

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID:
            return
        assert self.open[-1]["tag"] == tag, f"index.html closes {tag} inside {self.open[-1]['tag']}"
        self.open.pop()

    def handle_data(self, data: str) -> None:
        self.open[-1]["children"].append(data)


def index_tree() -> dict[str, Any]:
    """index.html as nested {tag, attrs, children}; every element must be closed in order."""

    parser = _Tree()
    parser.feed(INDEX.read_text(encoding="utf-8"))
    parser.close()
    assert parser.open == [parser.root], "index.html leaves an element open"
    return parser.root


_PAGE = r"""
Object.defineProperties(FakeText.prototype, {
  nodeType: { value: 3 },
  parentElement: { get() { return this.parent; } },
  data: {
    get() { return this.textContent; },
    set(value) {
      this.textContent = String(value);
      report({ type: "characterData", target: this, addedNodes: [] });
    },
  },
});
const camel = (name) => name.replace(/-([a-z])/g, (_, letter) => letter.toUpperCase());
function compoundMatches(node, compound) {
  const parts = compound.match(/^[a-z][\w-]*|[#.][\w-]+|\[[^\]]+\]/gi);
  if (!parts || parts.join("") !== compound) throw new Error(`selector not known: ${compound}`);
  return parts.every((part) => {
    if (part[0] === "#") return node.attributes.id === part.slice(1);
    if (part[0] === ".") return node.classList.contains(part.slice(1));
    if (part[0] !== "[") return node.tagName === part.toUpperCase();
    const [name, value] = part.slice(1, -1).split("=");
    const has = node.attributes[name] ??
      (name.startsWith("data-") ? node.dataset[camel(name.slice(5))] : undefined);
    if (has === undefined) return false;
    return value === undefined || has === value.replace(/^["']|["']$/g, "");
  });
}
Object.defineProperties(FakeElement.prototype, {
  nodeType: { value: 1 },
  childNodes: { get() { return this.children; } },
  parentElement: { get() { return this.parent; } },
  id: {
    get() { return this.attributes.id ?? ""; },
    set(value) { this.attributes.id = String(value); },
  },
});
FakeElement.prototype.matches = function (selector) {
  return selector.split(",").some((one) => {
    const steps = one.trim().split(/\s+/);
    if (!compoundMatches(this, steps.pop())) return false;
    let above = this.parent;
    while (steps.length) {
      while (above && !compoundMatches(above, steps[steps.length - 1])) above = above.parent;
      if (!above) return false;
      steps.pop();
      above = above.parent;
    }
    return true;
  });
};
FakeElement.prototype.closest = function (selector) {
  for (let node = this; node; node = node.parent) if (node.matches(selector)) return node;
  return null;
};
FakeElement.prototype.after = function (node) {
  const at = this.parent.children.indexOf(this);
  this.parent.insertBefore(node, this.parent.children[at + 1] ?? null);
};
let focused = null;
FakeElement.prototype.focus = function () { focused = this; };
FakeElement.prototype.blur = function () { if (focused === this) focused = null; };
Object.defineProperty(document, "activeElement", { get: () => focused || document.body });
// An event goes from its target up to the page; every listener's promise is waited for.
async function fire(target, type, extra = {}) {
  const event = { type, target, defaultPrevented: false, ...extra };
  event.preventDefault = () => { event.defaultPrevented = true; };
  const running = [];
  for (let node = target; node; node = node.parent) {
    event.currentTarget = node;
    for (const listener of node.listeners?.[type] || []) running.push(listener(event));
  }
  await Promise.all(running);
  await settle();
  return event;
}
async function settle() {
  for (let tick = 0; tick < 8; tick += 1) await new Promise((done) => setImmediate(done));
}

// ---- a mutation observer over the stand-in: records, then one callback in a microtask
const observers = [];
function report(record) {
  for (const watcher of observers) {
    let node = record.target;
    while (node && node !== watcher.root) node = node.parent;
    if (!node || !watcher.options[record.type]) continue;
    watcher.records.push(record);
    if (watcher.records.length === 1) {
      queueMicrotask(() => {
        const records = watcher.takeRecords();
        if (records.length) { watcher.calls += 1; watcher.callback(records); }
      });
    }
  }
}
class FakeMutationObserver {
  constructor(callback) { this.callback = callback; this.records = []; this.calls = 0; }
  observe(root, options) { this.root = root; this.options = options; observers.push(this); }
  takeRecords() { return this.records.splice(0); }
}
const appendNodes = FakeElement.prototype.append;
FakeElement.prototype.append = function (...nodes) {
  const given = nodes.filter((node) => node !== null && node !== undefined);
  appendNodes.call(this, ...given);
  if (given.length) {
    const addedNodes = this.children.slice(-given.length);
    report({ type: "childList", target: this, addedNodes });
  }
};
const replaceNode = FakeElement.prototype.replaceWith;
FakeElement.prototype.replaceWith = function (node) {
  const target = this.parent;
  replaceNode.call(this, node);
  if (target) report({ type: "childList", target, addedNodes: [node] });
};
if (observed) globalThis.MutationObserver = FakeMutationObserver;

// ---- index.html
function build(node) {
  const element = new FakeElement(node.tag);
  for (const [name, value] of Object.entries(node.attrs)) {
    element.attributes[name] = value;
    if (name === "class") element.className = value;
    if (name === "value") element.value = value;
    if (name === "disabled" || name === "hidden") element[name] = true;
    if (name.startsWith("data-")) element.dataset[camel(name.slice(5))] = value;
  }
  const inside = node.children.map((child) =>
    typeof child === "string" ? new FakeText(child) : build(child));
  if (node.tag === "template") element.content = fakeElement("fragment", "", inside);
  else appendNodes.call(element, ...inside);
  if (node.tag === "option") element.value = node.attrs.value ?? element.textContent.trim();
  if (node.tag === "textarea") element.value = element.textContent;
  if (node.tag === "select") {
    const options = element.querySelectorAll("option");
    element.value = (options.find((one) => "selected" in one.attributes) || options[0]).value;
  }
  return element;
}
const page = build(indexTree);
// The page's clock stands at `clock` until a scenario moves `pageNow`: no test depends on the day
// it is run on, and an analysis of the fixtures is as fresh as it was when it was made.
let pageNow = Date.parse(clock);
globalThis.Date = class extends Date {
  constructor(...at) { super(...(at.length ? at : [pageNow])); }
  static now() { return pageNow; }
};
document.body = page.querySelector("body");
document.querySelector = (selector) => page.querySelector(selector);
document.querySelectorAll = (selector) => page.querySelectorAll(selector);
window.location.search = address;
window.location.hash = fragment;
const documentListeners = [];
document.addEventListener = (type, listener) => documentListeners.push([type, listener]);
document.hidden = false;
const windowListeners = [];
window.addEventListener = (type, listener) => windowListeners.push([type, listener]);
// A link with another part after # opened in the same tab.
async function openLink(hash) {
  window.location.hash = hash;
  for (const [type, listener] of windowListeners) if (type === "hashchange") listener({ type });
  await settle();
}
globalThis.FormData = class {
  constructor(form) {
    this.fields = new Map();
    for (const field of form.querySelectorAll("input, textarea, select")) {
      if (field.attributes.name && !field.disabled) {
        this.fields.set(field.attributes.name, field.value);
      }
    }
  }
  get(name) { return this.fields.has(name) ? this.fields.get(name) : null; }
};

// ---- a backend that answers what `serve` answers: (path, options) => { status, body }
const requests = [];
let serve = () => ({ status: 401, body: { detail: { error: { message: "Sign in." } } } });
globalThis.fetch = async (path, options = {}) => {
  requests.push({
    path: String(path),
    method: options.method || "GET",
    ...(options.body ? { body: JSON.parse(options.body) } : {}),
  });
  const reply = await serve(String(path), options);
  if (!reply) throw new Error("no backend behind the page");
  return {
    ok: reply.status >= 200 && reply.status < 300,
    status: reply.status,
    json: async () => structuredClone(reply.body),
  };
};
const analyses = () => requests.filter((one) => one.path.startsWith("/v1/analyze"));
const $ = (selector) => page.querySelector(selector);
const shownText = (selector) => $(selector).textContent.replace(/\s+/g, " ").trim();
const chips = () => $("#tokens").querySelectorAll("span").map((name) => name.textContent);
const type = (selector, text) => { $(selector).value = text; return fire($(selector), "input"); };
const paste = (text, how = { inputType: "insertFromPaste" }) => {
  $("#radarText").focus();
  $("#radarText").value = text;
  return fire($("#radarText"), "input", how);
};
const hidden = (selector) => Boolean($(selector).hidden);
"""


def run_page(
    scenario: str,
    *,
    address: str = "",
    fragment: str = "",
    observed: bool = False,
    before: str = "",
    clock: str = "2026-06-06T12:05:00Z",
    **data: Any,
) -> Any:
    """`scenario` is an async function's body that returns JSON: it runs once app.js has started
    on the page opened at `address` ("?…") and `fragment` ("#…"). `data` are constants it may
    read; `before` runs before app.js. `observed` gives the page a mutation observer, so its texts
    are shown in Vietnamese. `clock` is the time it is: five minutes after the fixtures' candles."""

    assert harness.NODE is not None, "node is required to run the real app.js"
    page = {"address": address, "fragment": fragment, "observed": observed, "clock": clock}
    constants = {"indexTree": index_tree(), **page, **data}
    script = "\n".join(
        [
            harness._DOM_STAND_IN,
            *(f"const {name} = {json.dumps(value)};" for name, value in constants.items()),
            _PAGE,
            before,
            APP.read_text(encoding="utf-8"),
            "(async () => {\n  await settle();\n  const result = await (async () => {",
            scenario,
            "  })();",
            "  process.stdout.write(JSON.stringify(result ?? null), () => process.exit(0));",
            "})().catch((error) => { console.error(error); process.exit(1); });",
        ]
    )
    # The whole of app.js: more than Linux takes in one argument, so node reads it on stdin.
    done = subprocess.run(  # noqa: S603 - node on a script built here
        [harness.NODE, "-"],
        input=script,
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr[-3000:]
    return json.loads(done.stdout)
