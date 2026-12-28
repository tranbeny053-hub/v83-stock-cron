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


def test_heat_legend_and_metrics_only_news_copy_present() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    assert "Signal heat — not risk" in js
    assert html.count("Độ nóng của tín hiệu — không phải rủi ro") == 2
    assert "News disabled in METRICS_ONLY." in js
    assert "DEMO DATA" in js
    assert "DEGRADED DATA" in js
    assert "DATA UNAVAILABLE" in js
    assert "Watchlist persistence:" in js
    assert "Nơi lưu trữ, lần kiểm tra gần nhất: chưa rõ" in html


def test_frontend_assets_are_versioned_for_deploy_cachebust() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    # Keep both browser-facing asset tokens aligned for each frontend release.
    assert 'href="/styles.css?v=vi-20261229-a"' in html
    assert 'src="/app.js?v=vi-20261229-a"' in html
    assert 'const UCPE_FRONTEND_BUILD = "ops-ka1-build-fingerprint";' in js
    # The token moves with the view's version (review finding 3). A browser that kept the script
    # served under the token before would draw a decision_view.v1 screen over a v2 payload: the
    # script that renders v2 is never served under that older token.
    assert 'view.schema_version === "decision_view.v2"' in js
    # The token moved with the NG4P release (app.js changed since P7P: Vietnam-time display, #285),
    # with the Lean release (both files changed: the descriptive reference, #372, #374), and with
    # the loss line's release (app.js changed: the 24-hour loss line).
    # It moved again with the release-prep lane: the stylesheet gained the Decision view's layout
    # and the alert styles, and the script picks the alert class. A browser that kept either
    # file under the token before would draw the new classes unstyled, or a red banner again.
    for before in (
        "p7p-20261005-a",
        "p7p-20261011-a",
        "p7p-20261012-a",
        "ng4p-20261118-b",
        "lean-20261226-a",
        "firstscreen-20261228-a",
    ):
        assert before not in html
    assert "gate-alert-neutral" in js and ".gate-alert-neutral" in read_frontend("styles.css")
    tokens = set(re.findall(r"\?v=([\w.-]+)", html))
    assert tokens == {"vi-20261229-a"}, "one token, on the script and the stylesheet alike"


def test_recent_analysis_uses_operator_list_and_existing_detail_path() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")

    recent_tab = html.split('data-tab="recent"', maxsplit=1)[1].split("</button>")[0]
    assert "<span>Lịch sử</span>" in recent_tab
    assert 'id="recentPanel"' in html
    assert 'await sessionApi("/v1/runs")' in js
    assert 'if (run.detail_available)' in js
    assert 'row.addEventListener("click", () => openDetail(run))' in js
    assert 'document.createElement(run.detail_available ? "button" : "div")' in js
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
if (
  !recentSourceLabel({data_source: "feed", is_live_data: true}).includes("Live data")
) process.exit(7);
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
    assert 'loginPanel.classList.add("hidden")' in success_path
    assert 'workspace.classList.remove("hidden")' in success_path
    assert 'sessionStatus.textContent = "Ready"' in success_path
    assert "loginFailureMessage(error?.status, error?.payload)" in failure_path
    assert 'loginPanel.classList.add("hidden")' not in failure_path
    assert 'workspace.classList.remove("hidden")' not in failure_path
    assert "sessionStatus.textContent" not in failure_path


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


def test_single_analysis_has_six_timeframe_cards_not_primary_dropdown() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    single_section = html.split('id="singlePanel"', maxsplit=1)[1].split(
        'id="batchPanel"', maxsplit=1
    )[0]
    assert 'name="timeframe"' not in single_section
    assert "horizon-results" in single_section
    for timeframe in ("15m", "1H", "4H", "1D", "1W", "1M"):
        assert f'"{timeframe}"' in js


def test_ui_d1_3_groups_tactical_and_regime_timeframes_in_order() -> None:
    js = read_frontend("app.js")
    assert 'const tacticalTimeframes = ["15m", "1H", "4H"]' in js
    assert 'const regimeTimeframes = ["1D", "1W", "1M"]' in js
    assert "Tactical Horizon Matrix" in js
    assert "Regime Context" in js
    groups = js.split("function horizonGroups", maxsplit=1)[1].split(
        "function appendDefinitionRows", maxsplit=1
    )[0]
    assert groups.index('key: "tactical"') < groups.index('key: "regime"')
    assert groups.index("timeframes: tacticalTimeframes") < groups.index(
        "timeframes: regimeTimeframes"
    )


def test_ui_d1_3_uses_backend_timeframe_role_with_safe_fallback() -> None:
    js = read_frontend("app.js")
    role_chunk = js.split("function timeframeRoleFor", maxsplit=1)[1].split(
        "function timeframeGroupFor", maxsplit=1
    )[0]
    assert "decision_synthesis?.timeframe_role" in role_chunk
    assert "backendRole.tactical" in role_chunk
    assert "backendRole.raw_probability_hidden_by_default" in role_chunk
    assert "backendRole.plain_english" in role_chunk
    assert "fallbackTimeframeRoles" in role_chunk


def test_ui_d1_3_hides_long_horizon_raw_probability_in_collapsed_context() -> None:
    js = read_frontend("app.js")
    assert "role.rawProbabilityHidden" in js
    assert 'document.createElement("details")' in js
    assert "Advanced (uncalibrated context)" in js
    assert "Uncalibrated context. Treat these values as informational only." in js
    assert '"1W"' in js and "rawProbabilityHidden: true" in js
    assert '"1M"' in js and "rawProbabilityHidden: true" in js


def test_ui_d1_3_hard_gate_dominates_muted_probability() -> None:
    js = read_frontend("app.js")
    css = read_frontend("styles.css")
    assert 'item.status === "BLOCK"' in js
    assert "matrix-block-banner" in js
    assert 'decisionBadge("BLOCK", "block", alert)' in js
    assert "probability.informational_only === true" in js
    assert "Informational only" in js
    assert ".matrix-block-banner" in css
    assert ".matrix-probability-muted" in css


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


def test_ui_d1_3_matrix_has_no_permission_label_or_zone_inference() -> None:
    js = read_frontend("app.js")
    assert "can_enter_now = true" not in js
    assert "canEnterNow = true" not in js
    assert "> probability.p_" not in js
    assert "> display.prob_" not in js
    matrix_chunk = js.split("function overviewCard", maxsplit=1)[1].split(
        "function errorCard", maxsplit=1
    )[0]
    assert "scenarioPlanTextFields" not in matrix_chunk


def test_batch_timeframe_dropdown_includes_monthly() -> None:
    html = read_frontend("index.html")
    batch_section = html.split('id="batchPanel"', maxsplit=1)[1].split(
        'id="devPanel"', maxsplit=1
    )[0]
    assert 'name="timeframe"' in batch_section
    assert '<option value="1M">1 tháng (1M)</option>' in batch_section


def test_single_cards_and_detail_view_have_polished_layout_hooks() -> None:
    css = read_frontend("styles.css")
    js = read_frontend("app.js")
    assert "grid-template-columns: repeat(3, minmax(0, 1fr))" in css
    assert "grid-template-columns: repeat(2, minmax(0, 1fr))" in css
    assert "renderStructuredDetail" in js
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
    detail_chunk = js.split("function renderStructuredDetail", maxsplit=1)[1]
    assert "renderDecisionSynthesis(payload.decision_synthesis, payload)" in detail_chunk
    replacement = detail_chunk.split("detailPanel.replaceChildren(", maxsplit=1)[1]
    # The decision view (or a reopened run's own block) leads; the kept checks follow it.
    order = [
        replacement.index("...(decisionSection ? [decisionSection] : []),"),
        replacement.index("...(savedSection ? [savedSection] : []),"),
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


def test_ui_d1_5b_scenario_plan_styles_preserve_containment_and_priority() -> None:
    css = read_frontend("styles.css")
    chunk = css.split(".scenario-plan {", maxsplit=1)[1].split(
        ".probability-informational", maxsplit=1
    )[0]
    for marker in (
        "grid-column: 1 / -1",
        "min-width: 0",
        "max-width: 100%",
        "flex-wrap: wrap",
        "overflow-wrap: anywhere",
        "white-space: normal",
    ):
        assert marker in chunk
    assert "overflow: hidden" not in chunk
    assert "decision-badge-candidate" not in chunk


def test_decision_renderer_prioritizes_backend_blocks_and_advanced_context() -> None:
    js = read_frontend("app.js")
    css = read_frontend("styles.css")
    assert 'shownChecks(stack).find((item) => item.status === "BLOCK")' in js
    assert "raw_probability_hidden_by_default" in js
    assert "decision-advanced-probability" in js
    # The gate checks card and the future-quant block are retired from the default screen.
    for retired in ('item.key === "tail_risk"', "future_quant_v2_hooks", "decision_influence_frac"):
        assert retired not in js, retired
    assert ".actionability-block" in css
    assert "grid-column: 1 / -1" in css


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


def test_ui_d1_4_text_containment_safeguards_are_present() -> None:
    css = read_frontend("styles.css")
    for safeguard in (
        "overflow-wrap: anywhere",
        "min-width: 0",
        "minmax(0",
        "white-space: normal",
        "flex-wrap: wrap",
    ):
        assert safeguard in css
    for selector in (
        ".horizon-card",
        ".decision-context-card",
        ".actionability-row",
        ".detail-kv",
        ".detail-table",
        ".model-quality-education",
    ):
        assert selector in css
    assert "table-layout: fixed" in css


def test_ui_d1_4_does_not_clip_user_facing_cards() -> None:
    css = read_frontend("styles.css")
    assert "overflow: hidden" not in css
    assert "pre {" in css and "overflow: auto" in css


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


def test_ui_d1_4b_calibration_cards_preserve_containment() -> None:
    css = read_frontend("styles.css")
    for selector in (
        ".calibration-diagnostics",
        ".calibration-grid",
        ".calibration-timeframe-card",
        ".calibration-gate-badge",
        ".calibration-disclaimer",
    ):
        assert selector in css
    calibration_css = css.split(".calibration-diagnostics-mount", maxsplit=1)[1].split(
        ".decision-change-list", maxsplit=1
    )[0]
    assert "min-width: 0" in calibration_css
    assert "max-width: 100%" in calibration_css
    assert "overflow-wrap: anywhere" in calibration_css
    assert "flex-wrap: wrap" in calibration_css
    assert "overflow: hidden" not in calibration_css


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


def test_wave4a_honesty_copy_and_download_json_are_visible() -> None:
    html = " ".join(read_frontend("index.html").split())
    js = read_frontend("app.js")
    css = read_frontend("styles.css")
    assert 'id="heuristicBanner" lang="vi"' in html
    assert (
        "<span>Đây không phải dự báo đã được kiểm chứng, không phải lời khuyên tài chính và "
        "không hứa có lãi. Số lên/xuống cũ nằm trong phần Chi tiết.</span>" in html
    )
    assert html.count(">Chi tiết</button>") == 1
    assert 'detailButton.textContent = "Chi tiết";' in js
    assert "Download JSON" in js
    assert "downloadPayloadJson" in js
    assert "application/json" in js
    assert "model readiness" in js.lower()
    assert "horizon_approx_label" in js
    assert ".honesty-banner" in css
    assert ".global-probability-legend" in css


def test_wave4a2_cards_show_probabilities_without_repeated_note() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    assert html.count("Số lên/xuống cũ nằm trong phần Chi tiết.") == 1
    assert "probability-explainer compact" not in js
    assert "qualitativeCardLean" not in js
    assert "uncalibrated" + " — see Detail" not in js
    assert "Open Detail for full probability" + " breakdown." not in js
    overview_chunk = js.split("function overviewCard", maxsplit=1)[1].split(
        "function loadingCard", maxsplit=1
    )[0]
    assert "prob_up_pct" in js
    assert "prob_down_pct" in js
    assert "prob_timeout_pct" in js
    assert "[\"Up\", formatPct(display.prob_up_pct)]" in overview_chunk
    assert "[\"Down\", formatPct(display.prob_down_pct)]" in overview_chunk
    assert "[\"In band\", formatPct(display.prob_timeout_pct)]" in overview_chunk
    assert "Probability" not in overview_chunk
    assert "Breakdown" not in overview_chunk
    # The older Probability section is retired: the decision view carries its sentence.
    assert "section(\"Probability\"" not in js
    assert "view.range.explanation" in js


def test_served_reference_card_shows_backend_readiness_copy() -> None:
    card = extract_javascript_function(read_frontend("app.js"), "overviewCard")
    assert (
        "payload.decision_brief?.probability_type === "
        '"DESCRIPTIVE_REFERENCE_6BAR_INSIDE_BAND_FREQUENCY"'
        in card
    )
    assert "if (servedReference && backendText(referenceBrief.uncalibrated_banner))" in card
    assert "referenceLabel.textContent = referenceBrief.uncalibrated_banner" in card
    assert 'node.insertBefore(referenceLabel, node.querySelector("dl"))' in card


def test_served_reference_matrix_card_shows_label_after_headline_without_heat() -> None:
    card = extract_javascript_function(read_frontend("app.js"), "horizonCard")
    assert 'referenceLabel.className = "model-readiness"' in card
    assert "referenceLabel.textContent = referenceBrief.uncalibrated_banner" in card
    assert "node.append(headline);" in card
    assert card.index("node.append(headline);") < card.index("node.append(referenceLabel);")
    assert "node.classList.add(heatBand.className)" not in card
    assert "if (!servedReference && !screen)" in card
    assert 'node.style.setProperty("--heat-main", heatBand.mainColor)' in card


def test_frontend_does_not_present_placeholder_confidence_as_real_confidence() -> None:
    from crypto_probability_engine.detail.decision_brief import MODEL_READINESS_COPY

    js = read_frontend("app.js")
    html = read_frontend("index.html")
    assert "Confidence" not in js
    assert "confidence_frac" not in js
    # The fallback (a payload with neither a decision view nor a label) is the backend's own
    # readiness sentence, as an exact string literal (F-6).
    assert f'"{MODEL_READINESS_COPY}"' in js
    assert "Model readiness" not in html or "Confidence" not in html


def test_score_heat_uses_six_discrete_backend_score_bands() -> None:
    js = read_frontend("app.js")
    css = read_frontend("styles.css")
    for threshold in ("86", "71", "56", "41", "21"):
        assert threshold in js
    for color in ("#FF1A1A", "#F43F3F", "#DC2626", "#9F3A3A", "#5A4545", "#374151"):
        assert color in js
    for class_name in (
        "heat-extreme",
        "heat-very-hot",
        "heat-hot",
        "heat-warm",
        "heat-low",
        "heat-cold",
    ):
        assert class_name in js
        assert f".{class_name}" in css
    assert "getScoreHeatBand" in js
    assert "display.total_score" in js


def test_batch_cards_reuse_structured_detail_renderer() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    single_section = html.split('id="singlePanel"', maxsplit=1)[1].split(
        'id="batchPanel"', maxsplit=1
    )[0]
    assert 'id="detailPanel"' not in single_section
    assert "renderResults(target, payload.results, payload.errors, payload.items)" in js
    assert "target.append(overviewCard(payload))" in js
    assert "openDetail(payload)" in js
    assert "/v1/analyze/detail/" in js
    assert "payload.detail_view" in js
    assert "renderStructuredDetail(payload, detailView)" in js
    assert "Detail Analysis is unavailable for this result." in js


def test_failed_batch_replaces_stale_results_with_safe_failure_state() -> None:
    source = read_frontend("app.js")
    functions = "\n".join(
        extract_javascript_function(source, name)
        for name in (
            "loginFailureMessage",
            "batchFailureMessage",
            "renderBatchFailure",
            "runBatchAnalysis",
        )
    )
    sentinel = "SENTINEL-SUBMITTED-SYMBOL"
    script = f"""
{functions}
const target = {{
  children: [{{ textContent: "STALE BATCH RESULT" }}],
  replaceChildren(...children) {{ this.children = children; }},
  append(...children) {{ this.children.push(...children); }},
}};
const document = {{
  querySelector(selector) {{
    if (selector === "#batchResult") return target;
    throw new Error(`Unexpected selector: ${{selector}}`);
  }},
  createElement() {{ return {{ className: "", textContent: "" }}; }},
}};
let apiCalls = 0;
let lastBatchRequest = null;
const hideDetail = () => {{}};
const cancelSaveReceipts = () => {{}};
const bringIntoView = () => {{}};
const setLoading = () => {{}};
const setAnalysisActive = () => {{}};
const renderResults = () => {{}};
const updateStatusFromPayload = () => {{}};
const markRefreshed = () => {{}};
const api = async () => {{
  apiCalls += 1;
  throw {{
    status: 422,
    payload: {{ detail: [{{ type: "value_error", input: "{sentinel}" }}] }},
  }};
}};
const sessionApi = api;
(async () => {{
  await runBatchAnalysis({{ symbols: ["BTC"], analysisMode: "METRICS_ONLY", timeframe: "4H" }});
  const rejected = {{
    apiCalls,
    childCount: target.children.length,
    className: target.children[0].className,
    message: target.children[0].textContent,
  }};
  target.children = [{{ textContent: "ANOTHER STALE RESULT" }}];
  await runBatchAnalysis({{ symbols: [], analysisMode: "METRICS_ONLY", timeframe: "4H" }});
  const empty = {{
    apiCalls,
    childCount: target.children.length,
    className: target.children[0].className,
    message: target.children[0].textContent,
  }};
  console.log(JSON.stringify({{ rejected, empty }}));
}})().catch((error) => {{ console.error(error); process.exit(1); }});
"""
    completed = subprocess.run(
        ["node", "-e", script],
        check=True,
        capture_output=True,
        text=True,
    )
    states = json.loads(completed.stdout)

    assert states["rejected"] == {
        "apiCalls": 1,
        "childCount": 1,
        "className": "result-card error-card note-frame",
        "message": "Batch request was not accepted. Enter at least one symbol and try again.",
    }
    assert sentinel not in states["rejected"]["message"]
    assert states["empty"] == {
        "apiCalls": 1,
        "childCount": 1,
        "className": "result-card error-card note-frame",
        "message": "Enter at least one symbol to run batch analysis.",
    }


def test_watchlist_tab_symbol_view_and_detail_hooks_present() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    assert 'data-tab="watchlist"' in html
    assert 'id="watchlistPanel"' in html
    assert "Quay lại danh sách" in html
    assert 'id="watchlistResult"' in html
    assert "horizon-results" in html
    assert "openWatchlistSymbol(symbol)" in js
    assert "runTimeframeSet" in js
    assert "watchlistPayloads" in js
    assert "/v1/watchlist" in js
    assert "openDetail(payload)" in js
    assert "/v1/analyze/detail/" in js


def test_watchlist_analysis_context_joins_normalized_symbol_and_preserves_order() -> None:
    js = read_frontend("app.js")
    functions = "\n".join(
        extract_javascript_function(js, name)
        for name in (
            # formatRecentTime renders Vietnam time, so its formatters come with it.
            "vietnamTimeParts",
            "formatVietnamTime",
            "formatRecentTime",
            "recentSourceLabel",
            "latestRunsByNormalizedSymbol",
            "appendWatchlistAnalysis",
            "renderWatchlist",
        )
    )
    script = f"""
{functions}
class Element {{
  constructor(tag) {{
    this.tag = tag;
    this.children = [];
    this.textContent = "";
    this.className = "";
    this.listeners = {{}};
    this.attributes = {{}};
  }}
  setAttribute(name, value) {{ this.attributes[name] = value; }}
  append(...children) {{ this.children.push(...children); }}
  replaceChildren(...children) {{ this.children = children; }}
  addEventListener(name, callback) {{ this.listeners[name] = callback; }}
}}
const target = new Element("div");
const document = {{
  createElement: (tag) => new Element(tag),
  querySelector: (selector) => {{
    if (selector === "#watchlistList") return target;
    throw new Error(`Unexpected selector: ${{selector}}`);
  }},
}};
const setWatchlistStatus = () => {{}};
const openWatchlistSymbol = () => {{}};
const removeWatchlistSymbol = () => {{}};
const openDetail = () => {{}};
const symbols = ["ETH/USDT", "BTC/USDT", "SOL/USDT"];
const runs = [
  {{
    run_id: "btc-new",
    symbol: "btc",
    normalized_symbol: "BTC/USDT",
    as_of_utc: "2026-08-27T01:00:00Z",
    primary_timeframe: "4H",
    data_source: "feed",
    is_live_data: true,
    detail_available: true,
  }},
  {{
    run_id: "btc-old",
    symbol: "BTCUSDT",
    normalized_symbol: "BTC/USDT",
    as_of_utc: "2026-08-26T01:00:00Z",
    primary_timeframe: "1D",
    detail_available: true,
  }},
  {{
    run_id: "eth",
    symbol: "eth",
    normalized_symbol: "ETH/USDT",
    as_of_utc: "2026-08-27T00:00:00Z",
    primary_timeframe: "",
    data_source: "feed",
    is_live_data: false,
    detail_available: false,
  }},
];
renderWatchlist(symbols, "OK", runs);
const rows = target.children;
const summarize = (row) => ({{
  symbol: row.children[0].textContent,
  keptText: "data-keep-text" in row.children[0].attributes,
  contextText: row.children[2].textContent,
  contextChildren: row.children[2].children.map((child) => child.textContent),
  contextTags: row.children[2].children.map((child) => child.tag),
}});
console.log(JSON.stringify(rows.map(summarize)));
"""
    completed = subprocess.run(
        ["node", "-e", script],
        check=True,
        capture_output=True,
        text=True,
    )
    rows = json.loads(completed.stdout)

    assert [row["symbol"] for row in rows] == ["ETH/USDT", "BTC/USDT", "SOL/USDT"]
    assert all(row["keptText"] for row in rows), "a coin's name is never translated"
    assert rows[0]["contextChildren"][0].startswith("Last analyzed: ")
    assert rows[0]["contextChildren"][1:] == [
        "feed · Not live data",
        "Full breakdown not available after restart.",
    ]
    assert "button" not in rows[0]["contextTags"]
    assert "Primary timeframe: 4H" in rows[1]["contextChildren"]
    assert "feed · Live data" in rows[1]["contextChildren"]
    assert "Open latest analysis" in rows[1]["contextChildren"]
    assert rows[1]["contextTags"].count("button") == 1
    assert rows[2]["contextText"] == "No recent analysis found."
    assert "Not analyzed yet" not in rows[2]["contextText"]
    assert "never" not in rows[2]["contextText"].lower()
    assert "button" not in rows[2]["contextTags"]
    assert rows[2]["contextChildren"] == []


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


def test_refresh_control_and_persistence_badge_are_visible() -> None:
    html = read_frontend("index.html")
    js = read_frontend("app.js")
    css = read_frontend("styles.css")
    assert 'id="refreshButton"' in html
    assert 'id="refreshButton" type="button" disabled>Phân tích lại</button>' in html
    assert 'id="lastRefreshed"' in html
    assert "Chưa làm mới lần nào" in html
    assert 'id="persistenceStatusBadge"' in html
    assert "refreshCurrentView" in js
    assert "runSingleAnalysis" in js
    assert "runBatchAnalysis" in js
    assert "openWatchlistSymbol(currentWatchlistSymbol)" in js
    assert "refreshCooldownMs = 15000" in js
    assert "setAnalysisActive" in js
    assert ".shell-status-bar" in css
    assert ".status-badge" in css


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


def test_site_signature_is_visible_and_in_normal_flow() -> None:
    html = read_frontend("index.html")
    css = read_frontend("styles.css")
    assert "Copyright © 2026 by Kha" in html
    assert "site-signature" in html
    # The decoration and the phone's tab bar are fixed by design; the signature is not.
    plain = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    rules = re.findall(r"([^{}]*\.site-signature[^{}]*)\{([^{}]*)\}", plain)
    assert rules, "the signature has a rule of its own"
    for selector, body in rules:
        assert not re.search(r"(^|[;\s])position\s*:", body), selector.strip()
    assert any("font-family: Georgia" in body for _, body in rules)


def _css_rules() -> list[tuple[str, dict[str, str]]]:
    """Every rule of the stylesheet (inside a media query too): one selector, its declarations."""

    plain = re.sub(r"/\*.*?\*/", "", read_frontend("styles.css"), flags=re.DOTALL)
    rules = []
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", plain):
        parts = (part.split(":", 1) for part in body.split(";") if ":" in part)
        declared = {name.strip().lower(): value.strip().lower() for name, value in parts}
        rules.extend((selector.strip(), declared) for selector in selectors.split(","))
    return rules


def test_what_is_brought_into_view_stops_below_the_fixed_header() -> None:
    """The browser scrolls an element to the window's top, which the header covers: each one that
    app.js brings up needs a scroll margin higher than the header (69 px at most)."""

    brought = set(re.findall(r'bringIntoView\("(#\w+)"\)', read_frontend("app.js")))
    assert brought == {"#batchLoading", "#batchResult", "#coinChips"}
    margins = {
        selector: int(match.group(1))
        for selector, declared in _css_rules()
        for name in ("scroll-margin", "scroll-margin-top")
        if (match := re.match(r"(\d+)px", declared.get(name, "")))
    }
    for selector in sorted(brought):
        assert margins.get(selector, 0) >= 80, f"styles.css: {selector} needs a scroll-margin"


def test_no_rule_hides_what_guards_the_reader() -> None:
    """The sentences that say what a figure is not are on the page; the look may not take them off
    it. Nor may it colour a loss figure: every coin's has the page's own text colour."""

    rules = _css_rules()
    assert len(rules) > 300
    for name in (
        *("honesty-banner", "global-probability-legend", "compare-note", "not-validated"),
        *("first-no-trade", "compare-check"),
    ):
        mine = [rule for rule in rules if re.search(rf"\.{name}(?![\w-])", rule[0])]
        assert mine, f".{name} has no rule: is it still the class of that part?"
        for selector, declared in mine:
            value = {key: text.removesuffix("!important").strip() for key, text in declared.items()}
            assert value.get("display") != "none", selector
            assert value.get("visibility") not in ("hidden", "collapse"), selector
            assert not re.fullmatch(r"0*\.?0*%?", value.get("opacity", "1")), selector
            assert not re.fullmatch(r"0*\.?0*[a-z%]*", value.get("font-size", "1px")), selector
            assert value.get("content-visibility") != "hidden", selector
            assert value.get("clip", "auto") == "auto", selector
            assert value.get("clip-path", "none") == "none", selector
            assert value.get("color") != "transparent", selector
    figures = [rule for rule in rules if re.search(r"\.loss-figure(?![\w-])", rule[0])]
    assert figures
    colours = {declared["color"] for _, declared in figures if "color" in declared}
    assert colours <= {"var(--text)"}, colours
    for selector, declared in figures:
        for name in ("-webkit-text-fill-color", "background-clip", "opacity", "filter"):
            assert name not in declared, (selector, name)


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
    assert js.count('["In band", ') == 3
    assert "/ IN BAND ${formatCalibrationCount(distribution.TIMEOUT)}" in js
    assert "In band (inside the decision band)" in js and "Timeout" not in html
    assert "decision band" in PROBABILITY_EXPLANATION
    assert "not a clock timeout" in PROBABILITY_EXPLANATION
    assert "no decisive directional resolution" not in PROBABILITY_EXPLANATION


def _function_text(js: str, name: str) -> str:
    start = js.index(f"function {name}(")
    end = js.index("\nfunction ", start + 1)
    return js[start:end]


def test_the_decision_view_leads_the_card_in_the_plans_order() -> None:
    """Plan §14.1-§14.2 (owner rulings DP-A and DP-F, scope amended by the owner on
    2026-10-24 to add a Vietnam-time row immediately before each UTC row): when the backend sends a
    DecisionView, the card renders it first, in the plan's information order, and recomputes
    nothing."""

    js = read_frontend("app.js")
    rows = _function_text(js, "decisionViewRows")
    order = [
        '"Asset · venue"',
        '"Reference close (Vietnam)"',
        '"Reference close (UTC)"',
        '"Horizon end (Vietnam)"',
        '"Horizon end (UTC)"',
        '"Data"',
        '"Storage"',
        '"In band (inside the decision band)"',
        '"Up (above the band)"',
        '"Down (below the band)"',
        '"Evidence level"',
        '"Round-trip cost"',
        '"Evidence"',
        "dispositionLabel(view)",
    ]
    positions = [rows.index(label) for label in order]
    assert positions == sorted(positions)
    assert "* 100" not in rows and "100 *" not in rows, "the backend's fractions are only formatted"
    card = _function_text(js, "overviewCard")
    assert "const values = view ? [...decisionViewRows(payload, view), ...viewHeat] : [" in card
    assert (
        "const viewHeat = notAssessedByView(payload) || servedReference ? [] : [heatRow];" in card
    )
    # Owner ruling CLASS-B-4=A: each card carries the view's own sentence under its headline.
    assert "sentence.textContent = view.detail;" in card
    assert 'textBlock("p", view.detail, "decision-detail")' in _function_text(js, "horizonCard")
    assert "view ? decisionDataBanner(view.data) : dataBannerText(display)" in card
    assert 'headline.dataset.decisionState = view.state;' in card
    assert 'view.schema_version === "decision_view.v2"' in _function_text(js, "decisionViewOf")


def test_a_degraded_view_is_never_shown_as_live_ok() -> None:
    js = read_frontend("app.js")
    banner = _function_text(js, "decisionDataBanner")
    assert 'if (data.state === "OK")' in banner
    assert "DEGRADED DATA - " in banner
    detail = _function_text(js, "renderStructuredDetail")
    assert 'section("Decision view", [' in _function_text(js, "renderDecisionViewSection")
    assert "view ? renderDecisionViewSection(payload, view) : null;" in detail
    assert "...(decisionSection ? [decisionSection] : [])," in detail


def test_every_surface_defers_to_the_decision_view() -> None:
    """Review 1 of lane P, finding 1: the Single and Watchlist card (horizonCard) and the detail
    panel follow the view too, so no surface shows LIVE or a percentage the view does not."""

    js = read_frontend("app.js")
    horizon = _function_text(js, "horizonCard")
    assert "const view = decisionViewOf(payload);\n  if (view) {\n" in horizon
    assert "...decisionViewRows(payload, view)," in horizon
    assert 'textBlock("p", dataBannerFor(payload), "demo-banner")' in horizon
    assert "dataBannerText(display)" not in horizon
    view_branch, legacy_branch = horizon.split("} else {", 1)
    for legacy in ('"Interpretation"', '"Directional edge"', "matrixProbabilityBlock("):
        assert legacy not in view_branch and legacy in legacy_branch
    for directional in ("decisionLabelCopy", "matrixRawProbability(", "interpretation_label"):
        assert directional not in view_branch
    detail = _function_text(js, "renderStructuredDetail")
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
    assert 'const RETIRED_CHECKS = ["final_decision"];' in js
    assert "const ordered = shownChecks(items);" in _function_text(js, "renderActionabilityStack")
    assert "shownChecks(stack).find(" in _function_text(js, "matrixBlockingItem")
    # The timeframe card: no permission row beside the view, and none without one.
    horizon = _function_text(js, "horizonCard")
    assert "permission" not in horizon.lower() and "decision.label" not in horizon
    # The gate authority is displayed, never worded: one place reads its two sentences.
    blocks = _function_text(js, "gateFramingBlocks")
    assert "if (!hasGateFraming(gates)) return [];" in blocks
    assert blocks.index("gates.summary") < blocks.index("gates.framing")
    assert js.count("gates.framing") == 2 and js.count("gates.summary") == 2
    # Without an accepted directional permission the disposition never reads as a market call.
    assert "not a market call" in _function_text(js, "dispositionLabel")
    assert 'section("Gates", [' in _function_text(js, "renderStructuredDetail")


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
