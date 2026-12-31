"""A session that is still open is taken up at once when the page loads, and a closed one silently
shows the sign-in: nothing is asked of the person, and no error is shown."""

from __future__ import annotations

import pytest
from app_source import app_code
from page_stand_in import run_page

_SEE = """
  return {
    workspaceHidden: hidden("#workspace"), signInHidden: hidden("#loginPanel"),
    sessionStatus: $("#sessionStatus").textContent, loginStatus: $("#loginStatus").textContent,
    generation: sessionGeneration, order, asked: requests.map((one) => one.path),
  };
"""
# The order of what happens: the old data go, then the page is shown, then it is painted for work.
_ORDER = """
const order = [];
const started = () => ({ setMode: (mode) => order.push(`decor: ${mode}`), setOn() {}, burst() {} });
createDecor = started;
serve = (path) => (path === "/v1/build-info" ? { status: 200, body: {} } : first);
"""


def test_an_open_session_is_taken_up_at_once() -> None:
    state = run_page(
        _SEE,
        before=_ORDER + "const first = { status: 200, body: {} };",
    )
    assert state["workspaceHidden"] is False and state["signInHidden"] is True
    assert (state["sessionStatus"], state["loginStatus"]) == ("Ready", "")
    assert state["generation"] == 1 and state["order"] == ["decor: work"]
    # Who is asked: is the session open, and then for the list of followed coins. No analysis.
    assert state["asked"] == ["/v1/build-info", "/v1/system_status", "/v1/watchlist"]


@pytest.mark.parametrize("first", ["{ status: 401, body: {} }", "null"])
def test_a_closed_session_or_no_network_shows_the_sign_in_and_says_nothing(first: str) -> None:
    state = run_page(_SEE, before=_ORDER + f"const first = {first};")
    assert state["workspaceHidden"] is True and state["signInHidden"] is False
    assert (state["sessionStatus"], state["loginStatus"]) == ("Chưa đăng nhập", "")
    assert state["generation"] == 0 and state["order"] == []
    assert state["asked"] == ["/v1/build-info", "/v1/system_status"]


def test_it_is_the_last_thing_the_page_starts() -> None:
    code = app_code()
    assert code.rstrip().endswith("void restoreSession();")
    start = code.index("async function restoreSession() {")
    assert "api(" not in code[start : code.index("\n}\n", start)], "loadSystemStatus asks"
