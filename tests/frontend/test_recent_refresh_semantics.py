"""What the two loaders say to their callers: true for an answer, false for none. (Each list is read
again when its part of the page is opened: test_page_frame.py.)"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _extract_function(source: str, name: str) -> str:
    function_start = source.index(f"function {name}(")
    async_start = function_start - len("async ")
    start = async_start if source[async_start:function_start] == "async " else function_start
    opening_brace = source.index("{", function_start)
    depth = 0
    for index in range(opening_brace, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]
    raise AssertionError(f"Could not extract {name}")


def _loader_contract() -> dict[str, object]:
    source = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")
    functions = "\n".join(
        _extract_function(source, name)
        for name in ("loadSystemStatus", "loadRecentRuns")
    )
    script = f"""
let apiRejects = false;
let apiPayload = {{}};
let recentRuns = [];
let recentRunsSource = null;
const persistenceStatuses = [];
const calls = {{
  populateRecentFilters: [],
  renderRecentRuns: [],
  filterRecentRuns: [],
  selectedRecentFilters: 0,
}};
const recentList = {{ replaceChildren() {{}}, textContent: "" }};
const recentStatus = {{ replaceChildren() {{}}, textContent: "" }};
const document = {{
  querySelector(selector) {{
    if (selector === "#recentList") return recentList;
    if (selector === "#recentStatus") return recentStatus;
    return {{ replaceChildren() {{}}, textContent: "" }};
  }},
}};
async function api() {{
  if (apiRejects) throw new Error("request failed");
  return apiPayload;
}}
const sessionApi = api;
function updatePersistenceStatus(status) {{ persistenceStatuses.push(status); }}
function populateRecentFilters(runs) {{ calls.populateRecentFilters.push(runs); }}
function selectedRecentFilters() {{
  calls.selectedRecentFilters += 1;
  return {{}};
}}
function filterRecentRuns(runs, filters) {{
  calls.filterRecentRuns.push([runs, filters]);
  return runs;
}}
function renderRecentRuns(runs, source) {{ calls.renderRecentRuns.push([runs, source]); }}
{functions}
(async () => {{
  apiRejects = false;
  apiPayload = {{}};
  const systemSuccess = await loadSystemStatus();

  apiRejects = true;
  const systemFailure = await loadSystemStatus();

  apiRejects = false;
  apiPayload = {{ runs: [{{ run_id: "run-1" }}], source: "test" }};
  const recentSuccess = await loadRecentRuns();

  apiRejects = true;
  const recentFailure = await loadRecentRuns();

  console.log(JSON.stringify({{
    systemSuccess,
    systemFailure,
    persistenceStatuses,
    recentSuccess,
    recentFailure,
  }}));
}})();
"""
    completed = subprocess.run(
        ["node", "-e", script],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(completed.stdout)


def test_loader_success_failure_contract() -> None:
    contract = _loader_contract()

    assert contract["systemSuccess"] is True
    assert contract["systemFailure"] is False
    assert contract["persistenceStatuses"] == ["UNKNOWN"]
    assert contract["recentSuccess"] is True
    assert contract["recentFailure"] is False
