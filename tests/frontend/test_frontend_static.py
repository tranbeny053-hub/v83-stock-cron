from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from app_source import app_code

ROOT = Path(__file__).resolve().parents[2]


def read_frontend(name: str) -> str:
    """A frontend file. app.js without its text table: what these tests ask of it is what the
    code words, once, or no longer (app_source.py)."""

    return app_code() if name == "app.js" else read_whole(name)


def read_whole(name: str) -> str:
    return (ROOT / "frontend" / name).read_text(encoding="utf-8")


def extract_javascript_function(source: str, name: str) -> str:
    function_start = source.index(f"function {name}(")
    async_start = function_start - len("async ")
    start = async_start if source[async_start:function_start] == "async " else function_start
    opening_brace = source.index("{", start)
    depth = 0
    for index in range(opening_brace, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[start : index + 1]
    raise AssertionError(f"Could not extract {name}")


def test_frontend_app_is_valid_javascript() -> None:
    completed = subprocess.run(
        ["node", "--check", str(ROOT / "frontend" / "app.js")],
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 0, completed.stderr


def test_no_heat_and_no_score_on_the_page() -> None:
    """The heat of a signal was read as a call. No card, no heat, no score beside a coin: the score
    stands with the older formula's figures alone, as the backend sent it."""

    html = read_frontend("index.html")
    js = read_frontend("app.js")
    css = read_frontend("styles.css")
    for text in (html, js, css):
        for heat in ("heat", "Độ nóng"):
            assert heat not in text.lower() or heat not in text, heat
    figures = ("renderProbabilityInterpretation", "storedFormulaFold")
    assert js.count("total_score") == 2
    assert all(_function_text(js, name).count("total_score") == 1 for name in figures)
    assert "Watchlist persistence:" in js
    assert "Nơi lưu trữ, lần kiểm tra gần nhất: chưa rõ" in html


def test_frontend_assets_are_versioned_for_deploy_cachebust() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    # Keep both browser-facing asset tokens aligned for each frontend release.
    assert 'href="/styles.css?v=ov-20261231-a"' in html
    assert 'src="/app.js?v=ov-20261231-a"' in html
    # And the font the stylesheet asks for: its token is the page's.
    assert "/assets/ucpe-arcade.woff?v=ov-20261231-a" in read_frontend("styles.css")
    assert 'const UCPE_FRONTEND_BUILD = "ops-ka1-build-fingerprint";' in js
    # The token moves with the view's version (review finding 3). A browser that kept the script
    # served under the token before would draw a decision_view.v1 screen over a v2 payload: the
    # script that renders v2 is never served under that older token.
    assert 'view.schema_version === "decision_view.v2"' in js
    # The token moved with the NG4P release (app.js changed since P7P: Vietnam-time display, #285),
    # with the Lean release (both files changed: the descriptive reference, #372, #374), and with
    # the loss line's release (app.js changed: the 24-hour loss line).
    # It moved again with the release-prep lane (the alert styles), with the Vietnamese app, and
    # with the board: page, stylesheet and script changed together. A browser that kept one of the
    # three under the token before would draw the board without its look, or not at all.
    for before in (
        "p7p-20261005-a",
        "p7p-20261011-a",
        "p7p-20261012-a",
        "ng4p-20261118-b",
        "lean-20261226-a",
        "firstscreen-20261228-a",
        "vi-20261229-a",
    ):
        assert before not in html
    assert "gate-alert-neutral" in js and ".gate-alert-neutral" in read_frontend("styles.css")
    tokens = set(re.findall(r"\?v=([\w.-]+)", html))
    assert tokens == {"ov-20261231-a"}, "one token, on the script and the stylesheet alike"


def test_recent_analysis_uses_operator_list_and_existing_detail_path() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")

    recent_tab = html.split('data-tab="history"', maxsplit=1)[1].split("</button>")[0]
    assert "<span>Lịch sử</span>" in recent_tab
    assert 'id="tab-history"' in html
    assert 'await sessionApi("/v1/runs")' in js
    assert js.count("run.detail_available") == 1
    assert "Full breakdown not available after restart." in js
    assert "History is not durable right now." in js
    assert "No recent analyses yet." in js
    assert "Recent analyses could not be loaded:" in js
    assert 'target.replaceChildren();' in extract_javascript_function(js, "loadRecentRuns")


def test_recent_analysis_filters_and_context_are_local_and_fail_closed() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    functions = "\n".join(
        extract_javascript_function(js, name)
        for name in (
            "uniqueRecentValues",
            "filterRecentRuns",
            "recentSourceLabel",
            "recentEmptyMessage",
        )
    )
    single_timeframes = next(
        line for line in js.splitlines() if line.startswith("const singleTimeframes = ")
    )
    cases = """
const runs = [
  {symbol: "BTC", primary_timeframe: "2H", analysis_mode: "METRICS_ONLY"},
  {symbol: "BTC", primary_timeframe: "1D", analysis_mode: "NEWS_ADDON"},
  {symbol: "ETH", primary_timeframe: "15m", analysis_mode: "NEWS_ADDON"},
  {symbol: "SOL", primary_timeframe: "4H", analysis_mode: "NEWS_ADDON"},
  {symbol: "BTC", primary_timeframe: "1H", analysis_mode: "METRICS_ONLY"},
];
if (
  JSON.stringify(uniqueRecentValues(runs, "symbol")) !== JSON.stringify(["BTC", "ETH", "SOL"])
) process.exit(1);
const filtered = filterRecentRuns(runs, {symbol: "BTC", timeframe: "1D", mode: "NEWS_ADDON"});
if (filtered.length !== 1 || filtered[0].primary_timeframe !== "1D") process.exit(2);
if (recentEmptyMessage(0, "") !== "No recent analyses yet.") process.exit(3);
if (!recentEmptyMessage(3, "").includes("match the selected filters")) process.exit(4);
if (
  recentSourceLabel({data_source: "feed", is_live_data: false}) !== "feed · Not live data"
) process.exit(5);
if (recentSourceLabel({data_source: null, is_live_data: undefined}) !== "") process.exit(6);
// Real prices are the rule, and not said in every row; what is not known claims nothing.
if (recentSourceLabel({data_source: "feed", is_live_data: true}) !== "feed") process.exit(7);
if (recentSourceLabel({data_source: "feed"}).includes("Live data")) process.exit(8);
if (
  JSON.stringify(uniqueRecentValues(runs, "primary_timeframe", singleTimeframes)) !==
  JSON.stringify(["15m", "1H", "4H", "1D", "2H"])
) process.exit(9);
"""
    completed = subprocess.run(
        ["node", "-e", f"{single_timeframes}\n{functions}\n{cases}"],
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 0, completed.stderr
    assert all(
        filter_id in html
        for filter_id in (
            'id="recentSymbolFilter"',
            'id="recentTimeframeFilter"',
            'id="recentModeFilter"',
            'id="clearRecentFilters"',
        )
    )
    assert 'await sessionApi("/v1/runs")' in extract_javascript_function(js, "loadRecentRuns")
    populate_filters = extract_javascript_function(js, "populateRecentFilters")
    assert all(key in populate_filters for key in ("symbol", "primary_timeframe", "analysis_mode"))
    assert 'uniqueRecentValues(runs, "primary_timeframe", singleTimeframes)' in populate_filters
    assert "detail_available" not in extract_javascript_function(js, "filterRecentRuns")


def test_ops_ka1_build_fingerprint_is_backend_driven_at_startup() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    assert html.count("data-build-fingerprint") == 1
    marker = html.split("data-build-fingerprint", maxsplit=1)[1].split("</span>", maxsplit=1)[0]
    assert "Build fingerprint…" in marker
    assert "UCPE-W4C1-KA1-20260621-A" not in html
    assert "UCPE-W4C1-KA1-20260621-A" not in js
    assert 'fetch("/v1/build-info", {' in js
    assert 'cache: "no-store"' in js
    assert 'credentials: "include"' in js
    assert "response.ok" in js
    assert "payload.fingerprint" in js
    assert 'document.querySelectorAll("[data-build-fingerprint]")' in js
    assert 'marker.textContent = "Build fingerprint unavailable"' in js
    assert "void loadBuildFingerprint();" in js


def test_login_submit_failure_keeps_session_locked() -> None:
    js = read_frontend("app.js")
    handler = js.split(
        'document.querySelector("#loginForm").addEventListener("submit", async (event) => {',
        maxsplit=1,
    )[1].split("\n});", maxsplit=1)[0]
    success_path, failure_path = handler.split("} catch (error) {", maxsplit=1)

    assert "try {" in success_path
    assert "enterWorkspace();" in success_path
    enter = extract_javascript_function(js, "enterWorkspace")
    for line in ("loginPanel.hidden = true;", "workspace.hidden = false;"):
        assert line in enter and js.count(line) == 1, line
    assert 'sessionStatus.textContent = "Ready";' in enter
    # Two callers: the sign-in, and a session that is still open when the page loads.
    assert js.count("enterWorkspace();") == 2
    assert "loginFailureMessage(error?.status, error?.payload)" in failure_path
    for change in ("enterWorkspace", ".hidden", "sessionStatus.textContent"):
        assert change not in failure_path, change


def test_frontend_uses_backend_display_fields() -> None:
    js = read_frontend("app.js")
    assert "frontend_display" in js
    for forbidden in (
        "p_up_frac",
        "p_down_frac",
        "p_timeout_frac",
        "score_stack",
        "trend_summary",
        "news_influence_frac",
    ):
        assert forbidden not in js


def test_no_timeframe_is_chosen_and_all_six_are_analysed() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    slot = html.split('id="slot"', maxsplit=1)[1].split('id="board"', maxsplit=1)[0]
    assert "timeframe" not in slot and slot.count("<select") == 1
    assert 'const singleTimeframes = ["15m", "1H", "4H", "1D", "1W", "1M"];' in js


def test_raw_probabilities_stay_in_the_technical_part() -> None:
    """What the backend marks as hidden by default is in a closed part of a closed part."""

    js = read_frontend("app.js")
    part = _function_text(js, "renderProbabilityInterpretation")
    assert "if (timeframeRole.raw_probability_hidden_by_default === true) {" in part
    assert "Advanced heuristic probability" in part
    assert "Informational only" in js and "probability.informational_only === true" in js


def test_ui_d1_3_client_does_not_derive_tactical_alignment() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    css = read_frontend("styles.css")
    for forbidden in (
        "tacticalPayloads",
        "tacticalAlignmentState",
        "tacticalAlignmentCopy",
        "updateTacticalAlignment",
        "compatibleNonDirectional",
        '["WAIT", "WATCH"].includes(label)',
        "Tactical alignment unavailable",
        "Tactical horizons:",
        "data-tactical-alignment",
        "tactical-alignment",
    ):
        assert forbidden not in js
        assert forbidden not in html
        assert forbidden not in css


def test_the_board_infers_no_permission_from_a_figure() -> None:
    js = read_frontend("app.js")
    for inference in ("can_enter_now = true", "canEnterNow = true", "> probability.p_"):
        assert inference not in js, inference
    # The board draws tiles, which hold no chance, no score and no fraction (test_overview_data.py).
    board = js.split("let board = null;", maxsplit=1)[1].split(
        "function openDetail(", maxsplit=1
    )[0]
    for figure in ("_frac", "score", "prob_", "range.", "decision_synthesis"):
        assert figure not in board, figure
    assert "sort(" not in board, "no order but the one the coins were entered in"


def test_the_technical_part_has_every_section_it_had() -> None:
    js = read_frontend("app.js")
    for heading in (
        "Overview",
        'section("Decision view", [',
        'section("Saved analysis", [',
        'section("Decision", [',
        'section("Gates", [',
        "Market Data Quality",
        "Provider State",
        "Market Data v2 / Provider Observability",
        "Quant Signals",
        "News Add-on",
        "News Authority / Macro & Micro Context",
        "Debug / Raw JSON",
    ):
        assert heading in js
    assert "raw-json" in js
    assert "News analysis disabled for this run." in js


def test_decision_section_reads_backend_contract_and_renders_first() -> None:
    js = read_frontend("app.js")
    html = read_frontend("index.html")
    for marker in (
        "decision_synthesis",
        "actionability_stack",
        "model_quality_summary",
        "probability_interpretation",
    ):
        assert marker in js
    # The parts of the synthesis the retired sections read are no longer read at all.
    for retired in ("action_permission", "trade_plan_skeleton", "advisor_explanations"):
        assert retired not in js, retired
    detail_chunk = _function_text(js, "technicalSections")
    assert "renderDecisionSynthesis(payload.decision_synthesis, payload)" in detail_chunk
    replacement = detail_chunk.split("return [", maxsplit=1)[1]
    # The decision view leads; the kept checks follow it.
    order = [
        replacement.index("renderDecisionViewSection(payload, view, said)"),
        replacement.index("...(checksSection ? [checksSection] : []),"),
        replacement.index("renderModelQualitySection"),
        replacement.index('section("Overview"'),
        replacement.index('section("Gates"'),
    ]
    assert order == sorted(order)
    assert replacement.index("renderModelQualitySection") < replacement.index(
        'section("Overview"'
    )
    assert 'data-tab="decision"' not in html


def test_decision_renderer_has_no_client_side_decision_or_zone_inference() -> None:
    js = read_frontend("app.js")
    inference_patterns = (
        r"probability\.p_up\s*>\s*probability\.p_down",
        r"can_enter_now\s*=\s*true",
        r"canEnterNow\s*=\s*true",
        r"label\s*=\s*['\"](?:LONG|SHORT)['\"]",
    )
    assert not any(re.search(pattern, js, flags=re.IGNORECASE) for pattern in inference_patterns)
    # The scenario plan is retired from the default screen: no zone field is read any more.
    for zone_field in (
        "preferred_entry_zone",
        "acceptable_entry_zone",
        "chase_zone",
        "breakout_trigger",
        "pullback_trigger",
        "stop_invalidation",
        "take_profit_plan",
        "risk_reward_summary",
    ):
        assert zone_field not in js, zone_field


def test_decision_renderer_uses_safe_candidate_and_probability_copy() -> None:
    js = read_frontend("app.js")
    assert "Informational only" in js
    assert "probability.informational_only" in js
    # The decision card's labels are retired with it: app.js holds no candidate or call label.
    labels = ("decisionLabelCopy", "candidate (", '"No trade"', '"Avoid"', '"Wait"', '"Watch"')
    for label in labels:
        assert label not in js, label
    assert '"Buy"' not in js and '"Sell"' not in js


def test_frontend_contains_no_unsafe_decision_wording() -> None:
    combined = "\n".join(
        read_whole(name).lower() for name in ("app.js", "index.html", "styles.css")
    )
    forbidden = (
        "buy " "now",
        "sell " "now",
        "guaran" "teed",
        "safe " "trade",
        "sure " "long",
        "sure " "short",
        "will " "pump",
        "will " "dump",
        "win " "rate",
        "profit" "able",
        "confidence is " "high",
        "accuracy " "proven",
        "guaran" "teed " "profit",
    )
    assert not any(phrase in combined for phrase in forbidden)


def test_the_retired_checks_are_read_no_more() -> None:
    js = read_frontend("app.js")
    for retired in ('item.key === "tail_risk"', "future_quant_v2_hooks", "decision_influence_frac"):
        assert retired not in js, retired


def test_decision_reliability_uses_backend_summary_and_optional_samples() -> None:
    js = read_frontend("app.js")
    assert "quality.plain_english" in js
    assert "quality.warning" in js
    assert "quality.calibration_status" in js
    assert "quality.reliability_status" in js
    assert "quality.reliability_available" in js
    assert "quality.not_win_rate" in js
    assert "hasPayloadValue(quality.sample_count)" in js
    assert "hasPayloadValue(quality.sample_gate)" in js


def test_no_text_is_cut_off() -> None:
    """The widths are tried in a browser; here only what makes them possible. One rule hides what
    overflows: the class for words that are for a screen reader alone."""

    css = read_frontend("styles.css")
    assert "* { box-sizing: border-box; min-width: 0; }" in css
    assert css.count("overflow-wrap: anywhere") >= 4 and "minmax(0" in css
    hidden = [name for name, declared in _css_rules() if declared.get("overflow") == "hidden"]
    assert hidden == [".unseen"]
    assert "text-overflow" not in css and "line-clamp" not in css


def test_ui_d1_4_model_quality_uses_payload_fields_and_safe_fallbacks() -> None:
    js = read_frontend("app.js")
    for field in (
        "model_quality_summary",
        "reliability_status",
        "reliability_available",
        "not_win_rate",
        "reliability_warning",
        "sample_gate",
    ):
        assert field in js
    for safe_copy in (
        "Model quality: not measured yet.",
        "Probabilities are heuristic until enough resolved samples exist.",
        "This summary lists no calibration metric: measured calibration begins once the sample "
        "gate is met.",
        "Keep collecting samples; this is not reliability evidence and not profitability evidence.",
    ):
        assert safe_copy in js
    assert "renderModelQualityEducation" in js
    assert 'document.createElement("details")' in js


def test_ui_d1_4_only_renders_non_null_calibration_metrics() -> None:
    js = read_frontend("app.js")
    for field in (
        "sample_count",
        "sample_gate",
        "brier_score",
        "log_loss",
        "top_label_hit_rate",
    ):
        assert f"hasPayloadValue(quality.{field})" in js
    for invented_fragment in (
        '"15m": 37',
        '"1H": 30',
        '"4H": 8',
        '"1D": 0',
    ):
        assert invented_fragment not in js


def test_ui_d1_4b_fetches_all_calibration_diagnostics_once_with_cache() -> None:
    js = read_frontend("app.js")
    load_chunk = js.split("async function loadCalibrationDiagnostics", maxsplit=1)[1].split(
        "function formatCalibrationMetric", maxsplit=1
    )[0]
    assert js.count('sessionApi("/v1/calibration")') == 1
    assert js.count("/v1/calibration") == 1
    assert "singleTimeframes" not in load_chunk
    assert "include_buckets" not in load_chunk
    assert "calibrationDiagnosticsCacheTtlMs = 60000" in js
    assert "calibrationDiagnosticsCache" in load_chunk
    assert "calibrationDiagnosticsRequest" in load_chunk


def test_ui_d1_4b_reads_calibration_contract_fields() -> None:
    js = read_frontend("app.js")
    for field in (
        "sample_gate",
        "sample_count",
        "valid_count",
        "reliability_status",
        "brier_score",
        "log_loss",
        "top_label_hit_rate",
        "outcome_distribution",
        "version_mix_warning",
        "versions_present",
    ):
        assert field in js
    assert "Top-label hit rate (diagnostic)" in js
    assert "UP ${formatCalibrationCount" in js


def test_ui_d1_4b_has_loading_unavailable_and_null_fallbacks() -> None:
    js = read_frontend("app.js")
    assert "Live calibration diagnostics" in js
    assert "Loading calibration diagnostics…" in js
    assert "Calibration diagnostics unavailable. Keep using heuristic status." in js
    assert 'setAttribute("data-calibration-diagnostics", "")' in js
    assert 'return "—";' in js
    assert "formatCalibrationMetric" in js
    assert "formatCalibrationPercent" in js
    assert "formatCalibrationCount" in js
    assert "error_class" not in js


def test_ui_d1_4b_calibration_render_is_non_blocking_and_diagnostic_only() -> None:
    js = read_frontend("app.js")
    model_quality_chunk = js.split("function renderModelQualitySection", maxsplit=1)[1].split(
        "function renderTradePlanSkeleton", maxsplit=1
    )[0]
    assert "calibrationDiagnosticsMount()" in model_quality_chunk
    assert "loadCalibrationDiagnostics()" in model_quality_chunk
    assert ".then((payload)" in model_quality_chunk
    assert "renderCalibrationDiagnostics(payload, accepted)" in model_quality_chunk
    assert "calibrationContent?.replaceChildren" in model_quality_chunk
    assert "await loadCalibrationDiagnostics()" not in model_quality_chunk
    assert "hydrateCalibrationDiagnostics" not in js
    calibration_chunk = js.split(
        "async function loadCalibrationDiagnostics", maxsplit=1
    )[1].split("function renderModelQualityEducation", maxsplit=1)[0]
    for field in (
        "sample_gate",
        "sample_count",
        "brier_score",
        "log_loss",
        "top_label_hit_rate",
    ):
        assert field in calibration_chunk
    for decision_target in (
        "decision_label",
        "can_enter_now",
        "can_chase",
        "candidate_is_not_entry_permission",
        "gate_result",
        "actionability_stack",
    ):
        assert decision_target not in calibration_chunk
    assert ".reduce(" not in calibration_chunk


def test_ui_d1_4b_fix_exposes_persistent_browser_qa_hooks() -> None:
    js = read_frontend("app.js")
    assert "Live calibration diagnostics" in js
    assert "Read-only diagnostic" in js
    assert "data-calibration-diagnostics" in js
    mount_chunk = js.split("function calibrationDiagnosticsMount", maxsplit=1)[1].split(
        "function renderModelQualityEducation", maxsplit=1
    )[0]
    assert "Loading calibration diagnostics…" in mount_chunk
    assert "calibration-diagnostics-content" in mount_chunk


def test_ui_d1_4b_calibration_wording_is_explicitly_safe() -> None:
    js = read_frontend("app.js")
    calibration_chunk = js.split(
        "async function loadCalibrationDiagnostics", maxsplit=1
    )[1].split("function renderModelQualityEducation", maxsplit=1)[0]
    assert "Early diagnostic only — not accuracy, not profitability evidence, not trade EV." in js
    assert "Top-label hit rate (diagnostic)" in calibration_chunk
    unsafe = (
        "win " + "rate",
        "profit" + "able",
        "reliable " + "signal",
        "high " + "confidence",
        "guaran" + "teed",
        "safe " + "trade",
        "buy " + "now",
        "sell " + "now",
    )
    assert not any(phrase in calibration_chunk.lower() for phrase in unsafe)
    for line in js.splitlines():
        lowered = line.lower()
        if "accuracy" in lowered:
            assert "not accuracy" in lowered
        if "profitability evidence" in lowered:
            assert "not profitability evidence" in lowered
        if "trade ev" in lowered:
            assert "not trade ev" in lowered


def test_ui_d1_4b_does_not_hardcode_live_calibration_counts() -> None:
    js = read_frontend("app.js")
    for invented_fragment in (
        '"15m": 93',
        '"1H": 83',
        '"4H": 72',
        '"1D": 8',
        '"1W": 0',
        '"1M": 0',
    ):
        assert invented_fragment not in js


def test_ui_d1_4b_uses_endpoint_without_database_dependency() -> None:
    js = read_frontend("app.js").lower()
    assert "/v1/calibration" in js
    disallowed = (
        "supa" + "base",
        "psyco" + "pg",
        "db_" + "url",
        "post" + "gres://",
        "service" + "_role",
    )
    assert not any(marker in js for marker in disallowed)


def test_the_honesty_line_and_the_download_are_there() -> None:
    html = " ".join(read_frontend("index.html").split())
    js = read_frontend("app.js")
    assert (
        "<p>Các con số ở đây là ước tính chưa được kiểm chứng. Không phải lời khuyên tài chính, "
        "không hứa có lãi.</p>" in html
    )
    assert html.count("không hứa có lãi") == 1
    assert "Download JSON" in js and "downloadPayloadJson" in js and "application/json" in js


def test_no_confidence_is_presented() -> None:
    js = read_frontend("app.js")
    html = read_frontend("index.html")
    for text in (js, html):
        assert "Confidence" not in text and "confidence_frac" not in text
        assert "độ tin cậy" not in text.lower()


def test_the_followed_coins_have_a_part_of_their_own() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    assert 'data-tab="follow"' in html and 'id="tab-follow"' in html
    assert 'id="watchlistForm"' in html and 'id="watchlistList"' in html
    assert "/v1/watchlist" in js and "/v1/analyze/detail/" in js


def test_watchlist_history_failure_does_not_block_symbol_rendering() -> None:
    js = read_frontend("app.js")
    # loadWatchlist reads its answer's storage status through namedStorageStatus.
    load_watchlist = "\n".join(
        extract_javascript_function(js, name) for name in ("namedStorageStatus", "loadWatchlist")
    )
    script = f"""
{load_watchlist}
const calls = [];
const renders = [];
const api = async (path) => {{
  calls.push(path);
  if (path === "/v1/runs") throw new Error("history unavailable");
  return {{ symbols: ["ETH/USDT", "BTC/USDT"], persistence_status: "OK" }};
}};
const sessionApi = api;
const renderWatchlist = (symbols, status, runs) =>
  renders.push({{ symbols, status, hasRuns: runs !== undefined }});
const readLocalWatchlist = () => ["LOCAL/USDT"];
const writeLocalWatchlist = () => {{}};
const statusLine = {{ title: "" }};
const document = {{ querySelector: () => statusLine }};
(async () => {{
  await loadWatchlist();
  console.log(JSON.stringify({{ calls, renders, title: statusLine.title }}));
}})().catch((error) => {{ console.error(error); process.exit(1); }});
"""
    completed = subprocess.run(
        ["node", "-e", script],
        check=True,
        capture_output=True,
        text=True,
    )
    result = json.loads(completed.stdout)

    # loadWatchlist catches whatever its body throws, draws the browser's list and leaves the
    # error as the line's tooltip. A function missing from this cut-out would end there.
    assert result["title"] == "", f"loadWatchlist took its failure path: {result['title']}"
    assert sorted(result["calls"]) == ["/v1/runs", "/v1/watchlist"]
    assert result["renders"] == [
        {"symbols": ["ETH/USDT", "BTC/USDT"], "status": "OK", "hasRuns": False}
    ]


def test_failed_watchlist_mutations_replace_stale_success_with_safe_failure() -> None:
    source = read_frontend("app.js")
    functions = "\n".join(
        extract_javascript_function(source, name)
        for name in (
            "watchlistFailureMessage",
            "renderWatchlistMutationFailure",
            "addWatchlistSymbol",
            "removeWatchlistSymbol",
        )
    )
    sentinel = "SENTINEL-SUBMITTED-SYMBOL"
    script = f"""
{functions}
const statusTarget = {{ textContent: "Watchlist persistence: OK", title: "stale" }};
const persistenceStates = [];
const document = {{
  querySelector(selector) {{
    if (selector === "#watchlistStatus") return statusTarget;
    throw new Error(`Unexpected selector: ${{selector}}`);
  }},
}};
const updatePersistenceStatus = (status) => persistenceStates.push(status);
const readLocalWatchlist = () => [];
const writeLocalWatchlist = () => {{}};
const renderWatchlist = () => {{}};
let callCount = 0;
const api = async () => {{
  callCount += 1;
  throw {{
    status: 422,
    payload: {{ detail: [{{ type: "value_error", input: "{sentinel}" }}] }},
  }};
}};
const sessionApi = api;
(async () => {{
  await addWatchlistSymbol("{sentinel}");
  const add = {{ message: statusTarget.textContent, title: statusTarget.title }};
  statusTarget.textContent = "Watchlist persistence: OK";
  statusTarget.title = "stale";
  await removeWatchlistSymbol("{sentinel}");
  const remove = {{ message: statusTarget.textContent, title: statusTarget.title }};
  console.log(JSON.stringify({{ add, remove, persistenceStates, callCount }}));
}})().catch((error) => {{ console.error(error); process.exit(1); }});
"""
    completed = subprocess.run(
        ["node", "-e", script],
        check=True,
        capture_output=True,
        text=True,
    )
    states = json.loads(completed.stdout)

    expected_message = (
        "Watchlist persistence: WRITE FAILED. "
        "The watchlist change was not accepted. Check the entry and try again."
    )
    assert states == {
        "add": {"message": expected_message, "title": ""},
        "remove": {"message": expected_message, "title": ""},
        # A refused change carries no storage status: the header badge is not written to
        # (tests/frontend/test_watchlist_failure_badge.py renders every such case).
        "persistenceStates": [],
        "callCount": 2,
    }
    assert "persistence: OK" not in states["add"]["message"]
    assert "persistence: OK" not in states["remove"]["message"]
    assert sentinel not in states["add"]["message"]
    assert sentinel not in states["remove"]["message"]


def test_the_button_for_the_same_coins_again_and_the_storage_line_are_there() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    assert re.search(r'<button class="quiet" id="again" type="button"[^>]*aria-label="[^"]+"', html)
    assert 'id="persistenceStatusBadge"' in html
    assert "refreshCooldownMs = 15000" in js
    assert "setAnalysisActive" in js


def test_dev_mode_disabled_ux_copy_is_present_without_secret_names() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    assert "Dev Mode is disabled in this deployment." in html
    assert "Dev Mode is disabled in this deployment." in js
    assert "updateDevModeUx" in js
    assert "devModeStatus" in js


def test_frontend_has_no_direct_supabase_reference() -> None:
    combined = "\n".join(
        [
            read_whole("index.html"),
            read_whole("styles.css"),
            read_whole("app.js"),
        ]
    )
    for marker in ("SUPABASE_DB_URL", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY",
                   "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_WRITER_JWT", "UCPE_SPACE_DB_URL"):
        assert marker not in combined


def test_the_copyright_line_is_visible_and_in_normal_flow() -> None:
    html = read_frontend("index.html")
    # At the door and at the end of the page.
    assert html.count('<p class="copyright">© 2026 Kha</p>') == 2
    # The scene and the phone's row of parts are fixed by design; this line is not.
    mine = [declared for selector, declared in _css_rules() if ".copyright" in selector]
    assert mine and not any("position" in declared for declared in mine)


def _css_rules(*, media: bool = True) -> list[tuple[str, dict[str, str]]]:
    """Every rule of the stylesheet (inside a media query too): one selector, its declarations."""

    plain = re.sub(r"/\*.*?\*/", "", read_frontend("styles.css"), flags=re.DOTALL)
    if not media:
        plain = re.sub(r"@media[^{}]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", plain)
    rules = []
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", plain):
        parts = (part.split(":", 1) for part in body.split(";") if ":" in part)
        declared = {name.strip().lower(): value.strip().lower() for name, value in parts}
        rules.extend((selector.strip(), declared) for selector in selectors.split(","))
    return rules


def test_no_rule_hides_what_guards_the_reader() -> None:
    """The sentences that say what a figure is not are on the page; the look may not take them off
    it. Nor may it colour a loss figure: every coin's has the page's own text colour."""

    rules = _css_rules()
    assert len(rules) > 200
    html, js = read_frontend("index.html"), read_frontend("app.js")
    for name in (
        # The honesty line, the verdict, how to read, the label under a figure, the legend, a
        # detail's result, its quiet sentences and the whole label.
        *("caution", "strip", "intro", "note", "legend", "stamp", "aside", "seal"),
    ):
        assert re.search(rf'class="(?:[\w -]*\s)?{name}[\s"]', html) or f'"{name}"' in js, name
        mine = [rule for rule in rules if re.search(rf"\.{name}(?![\w-])", rule[0])]
        assert mine, f".{name} has no rule: is it still the class of that part?"
        for selector, declared in mine:
            value = {key: text.removesuffix("!important").strip() for key, text in declared.items()}
            assert value.get("display") != "none", selector
            assert value.get("visibility") not in ("hidden", "collapse"), selector
            assert "opacity" not in value and "filter" not in value, f"{selector}: never dimmed"
            assert not re.fullmatch(r"0*\.?0*[a-z%]*", value.get("font-size", "1px")), selector
            assert value.get("content-visibility") != "hidden", selector
            assert value.get("clip", "auto") == "auto", selector
            assert value.get("clip-path", "none") == "none", selector
            assert value.get("color") != "transparent", selector
            assert float(re.sub(r"[a-z]+$", "", value.get("font-size", "12px"))) >= 12, selector
    figures = [rule for rule in rules if re.search(r"\.(loss|figure)(?![\w-])", rule[0])]
    assert figures
    # An old figure is paler, all of them alike, and as large as it was.
    old = {".band.old .loss", ".loss-part.old .figure"}
    assert old <= {selector for selector, _ in figures}
    for selector, declared in figures:
        if selector in old:
            assert declared == {"color": "#a393ad"}, selector
            continue
        for name in ("color", "-webkit-text-fill-color", "background-clip", "opacity", "filter"):
            assert name not in declared, (selector, name)


def test_a_red_block_can_be_seen_and_red_is_a_warning_alone() -> None:
    """Red marks what the backend warns of: the blocks and their key, the bolt, a cell's corner, the
    sign of a reason and the bar of a risk gate. No button, word or figure is red."""

    rules = _css_rules()
    for name in (".blocks i", ".key i"):
        (declared,) = [declared for selector, declared in rules if selector == name]
        assert declared["background"] == "var(--red)", name
        assert int(declared["height"].removesuffix("px")) >= 4, name
    red = {
        selector
        for selector, declared in rules
        if any("var(--red)" in value for value in declared.values())
    }
    assert red == {
        *(".blocks i", ".key i", ".bolt", ".cell.thin::before", ".mark.on", ".gate-alert-risk"),
        ".logo",  # The shade of the app's own name.
    }


def test_the_sheet_lies_over_the_page_and_never_in_it() -> None:
    """The sheet has the frame's class too, whose own `position` beats the browser's `fixed` for an
    open dialog. In the page's flow, opening it threw a scrolled page up to the top."""

    (opening,) = re.findall(r'<dialog[^>]*\bid="whyBox"[^>]*>', read_frontend("index.html"))
    names = re.search(r'class="([^"]+)"', opening)[1].split()
    own = "|".join(["dialog", "#whyBox", r"\[open\]", ":modal", *(rf"\.{name}" for name in names)])

    def mine(rules: list[tuple[str, dict[str, str]]]) -> list[tuple[str, dict[str, str]]]:
        return [rule for rule in rules if re.fullmatch(f"(?:{own})+", rule[0])]

    def weight(selector: str) -> tuple[int, int]:
        return selector.count("#"), len(re.findall(r"[.\[:]", selector))

    rules = mine(_css_rules(media=False))
    assert {".frame", ".sheet"} <= {selector for selector, _ in rules}
    for name, wanted in (("position", "fixed"), ("inset", "0"), ("height", "fit-content")):
        # As a browser does it: of all rules with this declaration the heaviest, and then the last.
        given = [(weight(selector), at) for at, (selector, one) in enumerate(rules) if name in one]
        assert given, f"no rule gives the sheet its {name}"
        assert rules[max(given)[1]][1][name] == wanted, name
        # The same on every screen: a media query that said something else would come after them.
        everywhere = [rule for rule in mine(_css_rules()) if name in rule[1]]
        assert len(everywhere) == len(given), f"{name} in a media query"


def test_no_secret_markers_in_frontend() -> None:
    combined = "\n".join(
        [
            read_whole("index.html"),
            read_whole("styles.css"),
            read_whole("app.js"),
        ]
    )
    for marker in (
        "APP_ACCESS_CODE_HASH",
        "DEV_MODE_CODE_HASH",
        "CONTROLLED_SMOKE_CODE_HASH",
        "SESSION_SIGNING_KEY",
        "FRED_API_KEY",
        "NEWSAPI_KEY",
        "API_KEY",
        "PASSWORD",
        "PRIVATE_KEY",
    ):
        assert marker not in combined


def test_live_smoke_script_is_flag_gated() -> None:
    script = (ROOT / "scripts" / "live_smoke.py").read_text(encoding="utf-8")
    assert "UCPE_LIVE_SMOKE_ENABLED" in script
    assert "SKIP:" in script
    assert "data_mode=\"live\"" in script


def test_ux1_in_band_is_the_terminal_band_outcome_never_a_timeout() -> None:
    """Plan §14.3: the third outcome is the terminal return inside the decision band (the resolver's
    _realized_label), so no label may imply a clock timeout or an unresolved direction."""

    from crypto_probability_engine.detail.decision_brief import PROBABILITY_EXPLANATION

    html = read_frontend("index.html")
    js = read_frontend("app.js")
    assert '"Timeout"' not in js and "/ TIMEOUT " not in js
    assert js.count('["In band", ') == 1
    assert "/ IN BAND ${formatCalibrationCount(distribution.TIMEOUT)}" in js
    assert "In band (inside the decision band)" in js and "Timeout" not in html
    assert "decision band" in PROBABILITY_EXPLANATION
    assert "not a clock timeout" in PROBABILITY_EXPLANATION
    assert "no decisive directional resolution" not in PROBABILITY_EXPLANATION


def _function_text(js: str, name: str) -> str:
    start = js.index(f"function {name}(")
    end = js.index("\nfunction ", start + 1)
    return js[start:end]


def test_the_decision_view_keeps_the_plans_order() -> None:
    """Plan §14.1-§14.2 (owner rulings DP-A and DP-F, scope amended by the owner on 2026-10-24 to
    add a Vietnam-time row immediately before each UTC row): the view's rows stand in the plan's
    information order (test_decision_view_rendering.py renders them), and nothing is recomputed."""

    js = read_frontend("app.js")
    rows = _function_text(js, "decisionViewRows")
    assert "* 100" not in rows and "100 *" not in rows, "the backend's fractions are only formatted"
    assert 'view.schema_version === "decision_view.v2"' in _function_text(js, "decisionViewOf")
    # Owner ruling CLASS-B-4=A: the view's own sentence stands under its headline, wherever that is.
    for name in ("renderDecisionViewSection", "resultPart"):
        part = _function_text(js, name)
        assert part.index("view.headline") < part.index("view.detail"), name


def test_the_state_of_the_data_is_the_views_everywhere() -> None:
    js = read_frontend("app.js")
    detail = _function_text(js, "technicalSections")
    assert 'section("Decision view", [' in _function_text(js, "renderDecisionViewSection")
    assert "...(view ? [renderDecisionViewSection(payload, view, said)] : [])," in detail
    # The open part: the backend's word and sentence; nothing but its own tone makes it plain.
    data = _function_text(js, "dataPart")
    assert 'data?.tone === "ok"' in data and '${data?.word}`, "poor")' in data
    assert "LIVE" not in data and "is_live_data" not in data


def test_every_part_of_a_detail_defers_to_the_decision_view() -> None:
    """Review 1 of lane P, finding 1: the technical part follows the view too, so no part shows
    LIVE or a percentage the view does not."""

    js = read_frontend("app.js")
    detail = _function_text(js, "technicalSections")
    assert 'view\n          ? ["Data", decisionDataText(view.data)]' in detail
    assert (
        ': ["Live data", keptValue(saved, display.is_live_data, kept.data?.is_live_data)],'
    ) in detail
    assert "...legacyProbabilityRows(payload, [" not in detail
    assert '...(view ? [["Decision view", decisionDataText(view.data)]] : []),' in detail
    assert "renderDecisionSynthesis(payload.decision_synthesis, payload)" in detail
    interpretation = _function_text(js, "renderProbabilityInterpretation")
    assert "legacyProbabilityRows(payload, probabilityValues(probability))" in interpretation
    row = _function_text(js, "renderActionabilityRow")
    assert 'item.key === "data_quality" && view && view.data?.state !== "OK"' in row
    assert "Resolution probability" not in js, "§14.3: In band is never 'unresolved'"
    outside = '["Up + Down (outside the band)", formatFractionPct(probability.resolution_'
    assert outside + "probability)]" in js


def test_the_older_decision_sections_are_retired_from_the_default_screen() -> None:
    """The Class-B redesign, step 3 (the parity review's order): the gate checks card, the older
    Probability section, the advisor explanation with its conditions, the scenario plan, the
    future-quant block, every permission row, the decision card and the gate brief with its four
    lists are not rendered on any surface. app.js holds none of their renderers, labels or
    sentences, and words no framing of its own: the decision view carries the gate authority."""

    js = read_frontend("app.js")
    for renderer in (
        "renderFinalDecisionCard",
        "renderRiskSummary",
        "renderAdvisorExplanations",
        "renderTradePlanSkeleton",
        "renderFutureQuantHooks",
        "renderDecisionBrief",
        "renderPermissionRow",
        "permissionPlan",
        "permissionNo",
        "primaryDecisionReason",
        "briefListGroup",
        "gateBriefTitle",
        "gateFramingNote",
        "gateSummaryFor",
        "readinessText",
        "matrixConcernItem",
        "decisionLabelTone",
    ):
        assert renderer not in js, renderer
    for text in (
        "Gate checks",
        "Risk summary",
        "Risk / Gates",
        "Risk note",
        "Gate note",
        "Gate brief",
        "Advisor explanation",
        "What could change the decision",
        "Scenario plan",
        "Future Quant V2",
        "Immediate action",
        "Observe only",
        "Plan only",
        "Chase",
        "Primary reason",
        "Next action",
        "Key Reasons",
        "Hard Blockers",
        "Watchlist Triggers",
        "Invalidation Conditions",
        "State summary",
        "Disclaimer",
        "Why this is limited",
        "Wait for confirmation",
        "Safety notes",
        "Candidate",
        "No decision synthesis for this run",
        "Keep using the Decision summary",
        "\"The gates' disposition",
        "no reason to act",
    ):
        assert text not in js, text
    # What the kept sections still read from the synthesis, and nothing of the retired ones.
    synthesis = _function_text(js, "renderDecisionSynthesis")
    assert 'return section("Decision", [' in synthesis
    assert "renderProbabilityInterpretation(" in synthesis
    assert "renderActionabilityStack(synthesis.actionability_stack, payload)," in synthesis
    assert "return null;" in synthesis, "a run without a synthesis has no such section"
    for field in (
        "synthesis.decision_synthesis",
        "what_would_change_decision",
        "risk_note",
        "state_summary",
        "watchlist_triggers",
        "invalidation_conditions",
        "hard_blockers",
        "brief.disclaimer",
    ):
        assert field not in js, field
    # The stack's copy of the decision card's label is not listed, and raises no banner.
    # Nor is the one that repeats a figure of the older formula outside its one heading.
    assert 'const RETIRED_CHECKS = ["final_decision", "directional_edge"];' in js
    assert "const ordered = shownChecks(items);" in _function_text(js, "renderActionabilityStack")
    # An open detail: no permission row beside the view, and none without one.
    # (Read one by one: test_vietnam_time_display.py takes a list of names for a cut-list.)
    for part in map(
        lambda name: _function_text(js, name),
        "liveDetail resultPart dataPart storedDetail drawCell drawLine".split(),
    ):
        assert "permission" not in part.lower() and "decision.label" not in part, part[:40]
    # The gate authority is displayed, never worded: one place reads its two sentences.
    blocks = _function_text(js, "gateFramingBlocks")
    assert "if (!hasGateFraming(gates)) return [];" in blocks
    assert blocks.index("gates.summary") < blocks.index("gates.framing")
    # That place, the check that both are there, and a stored run's two parts (OV-FE-3b).
    assert js.count("gates.framing") == 3 and js.count("gates.summary") == 4
    stored = _function_text(js, "storedResultPart") + _function_text(js, "renderSavedRun")
    assert stored.count("gates.framing") == 1 and stored.count("gates.summary") == 2
    # Without an accepted directional permission the disposition never reads as a market call.
    assert "not a market call" in _function_text(js, "dispositionLabel")
    assert 'section("Gates", [' in _function_text(js, "technicalSections")


def test_an_accepted_permission_and_accepted_evidence_show_their_state() -> None:
    """Owner ruling 2026-10-06: accepted forecast evidence shows its accepted state, and an
    accepted directional permission is shown without "not a market call" while staying
    explicitly non-advisory. test_accepted_state_rendering.py renders it; these pin the wiring."""

    js = read_frontend("app.js")
    frame = "(accepted directional permission; not financial advice)"
    text = _function_text(js, "dispositionLabel")
    assert "view && view.directional_permission" in text and f"Gate disposition {frame}" in text
    # The sentence that frames the gates under an accepted state is the backend's own.
    assert "Not financial advice: it never tells you to trade, and hard gates" not in js
    assert "view && view.accepted_claim ? view : null" in _function_text(js, "acceptedViewOf")
    assert "view.accepted_claim\n        ? view.headline" in _function_text(js, "decisionViewRows")
