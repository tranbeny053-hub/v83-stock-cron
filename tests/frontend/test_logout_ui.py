"""Signing out leaves nothing of the session on the page, whatever ended it.

On the real page (page_stand_in.py): every place that holds the operator's data is filled first,
then the session ends. What a late answer writes after that is cleared again by the next sign-in.
"""

from __future__ import annotations

from typing import Any

import fullscreen_goldens as goldens
import pytest
from page_stand_in import run_page

_FILLED = r"""
  const RUN = { run_id: "run_1", symbol: "AVAX/USDT", normalized_symbol: "AVAX/USDT",
    primary_timeframe: "4H", analysis_mode: "METRICS_ONLY", as_of_utc: "2026-12-29T02:06:00Z",
    detail_available: true };
  serve = (path) => ({ status: 200, body: path === "/v1/analyze" ? payload
    : path === "/v1/runs" ? { runs: [RUN], source: "durable" }
    : path === "/v1/watchlist" ? { symbols: ["AVAX/USDT"], persistence_status: "OK" }
    : path.startsWith("/v1/analyze/detail/") ? stored : {} });
  $("#accessCode").value = "operator secret";
  await fire($("#loginForm"), "submit");
  const tab = (at) => fire($("nav").querySelectorAll("button")[at], "click");
  await tab(1);
  await tab(2);
  $("#recentSymbolFilter").value = "AVAX/USDT";
  await fire($("#recentList").querySelector("button"), "click");
  $("#devResult").textContent = "operator data";
  await type("#radarText", "AA/USDT");
  await tab(0);
  await fire($("#start"), "click");
  await fire($("#cell-AA-1H"), "click");
  calibrationDiagnosticsCache = { status: "cached" };
  calibrationDiagnosticsCachedAt = 123;
  calibrationDiagnosticsRequest = Promise.resolve();
  updatePersistenceStatus("OK");
  refreshReadyAt = Date.now() + 9999;
  const lists = ["#recentList", "#watchlistList", "#devResult", "#bands", "#usualTokens"];
  const data = () => ({
    lists: lists.map((name) => $(name).children.length),
    recentStatus: $("#recentStatus").textContent,
    filters: ["#recentSymbolFilter", "#recentTimeframeFilter", "#recentModeFilter"].map((name) =>
      $(name).value),
    runs: [recentRuns.length, recentRunsSource],
    board: [board, openCell, openRecord].map((one) => one !== null),
    held: [overviewPayloads.size, followedCoins.length],
    calibration: [calibrationDiagnosticsCache, calibrationDiagnosticsCachedAt,
      calibrationDiagnosticsRequest],
  });
  const session = () => ({
    workspaceHidden: hidden("#workspace"), signInShown: !hidden("#loginPanel"),
    status: $("#sessionStatus").textContent, code: $("#accessCode").value,
    badge: $("#persistenceStatusBadge").dataset.persistenceStatus,
    said: $("#loginStatus").textContent,
  });
"""
EMPTY = {
    "lists": [0] * 5,
    "recentStatus": "Recent analyses not loaded yet.",
    "filters": ["", "", ""],
    "runs": [0, None],
    "board": [False, False, False],
    "held": [0, 0],
    "calibration": [None, 0, None],
}


def _run(scenario: str) -> Any:
    payload = goldens._analysis()
    return run_page(
        _FILLED + scenario, payload=payload, stored=goldens._reopened(payload)["detail"]
    )


def test_the_places_are_filled_before_the_session_ends() -> None:
    data = _run("return data();")
    assert all(data["lists"]), data["lists"]
    assert data["runs"] == [1, "durable"] and data["filters"][0] == "AVAX/USDT"
    assert data["board"] == [True, True, True] and data["held"] == [1, 1]


def test_clearing_the_operators_data_leaves_the_session_as_it_is() -> None:
    result = _run("clearOperatorData(); return [data(), session()];")
    assert result[0] == EMPTY
    assert result[1]["workspaceHidden"] is False and result[1]["signInShown"] is False
    assert result[1]["status"] == "Ready" and result[1]["badge"] == "OK"


@pytest.mark.parametrize("how", ["sign-out", "expired"])
def test_the_end_of_a_session_clears_the_page_and_its_state(how: str) -> None:
    result = _run(
        f"""
  if ({str(how == "expired").lower()}) handleSessionExpired(sessionGeneration);
  else await fire($("#logoutButton"), "click");
  return [data(), session(), analysisActive, refreshReadyAt, shownTab()];
"""
    )
    expired = "Your session expired. Please sign in again."
    assert result[0] == EMPTY
    assert result[1] == {
        **{"workspaceHidden": True, "signInShown": True, "status": "Locked", "code": ""},
        **{"badge": "UNKNOWN", "said": expired if how == "expired" else ""},
    }
    assert result[2:] == [False, 0, "board"]


def test_what_a_late_answer_writes_after_a_sign_out_is_gone_at_the_next_sign_in() -> None:
    result = _run(
        """
  await fire($("#logoutButton"), "click");
  for (const name of lists) $(name).append(new FakeElement("li"));
  recentRuns = [RUN];
  serve = () => ({ status: 200, body: {} });
  await fire($("#loginForm"), "submit");
  return data();
"""
    )
    assert result == EMPTY
