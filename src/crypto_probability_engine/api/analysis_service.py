"""End-to-end analysis service wiring for Sprint 1."""

from __future__ import annotations

import asyncio
import hashlib
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import wait as wait_for_futures
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import BackgroundTasks

from crypto_probability_engine.adapters.http_client import PROVIDER_COALESCING
from crypto_probability_engine.adapters.long_candles import (
    LONG_TIMEFRAMES,
    PendingLongCandles,
    start_long_candles,
)
from crypto_probability_engine.adapters.provider_selection import (
    ProviderSelectionError,
    select_market_data,
)
from crypto_probability_engine.adapters.public_market import BinancePublicAdapter
from crypto_probability_engine.adapters.types import MarketSnapshot
from crypto_probability_engine.api import commit_reconciliation as _reconciliation
from crypto_probability_engine.api import save_receipt as _save_receipt
from crypto_probability_engine.api.errors import api_error
from crypto_probability_engine.api.schemas import (
    AnalysisRequest,
    AnalysisResponse,
    AssetClass,
    BoardDisplay,
    Chances,
    ErrorCode,
    FirstScreen,
    RiskLine,
)
from crypto_probability_engine.calibration.skill import (
    evidence_for_gate,
    get_cached_skill_evidence,
    insufficient_skill_evidence,
)
from crypto_probability_engine.config.defaults import (
    DEFAULT_PHASE1A,
    DISTRIBUTIONAL_METHODOLOGY_VERSION,
    METHODOLOGY_VERSION,
    MODEL_VERSION,
    TIMEFRAME_SECONDS,
    min_history_for,
)
from crypto_probability_engine.config.env_flags import QUANT_V2_SHADOW_ENABLED
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.config.unit_discipline import utc_now
from crypto_probability_engine.derivatives_intel.block import build_derivatives_intelligence
from crypto_probability_engine.derivatives_intel.schemas import (
    METHODOLOGY_VERSION_V0,
    METHODOLOGY_VERSION_V1,
)
from crypto_probability_engine.detail.board_display import (
    OLD_AFTER_THE_NEXT_CLOSE,
    build_board_display,
)
from crypto_probability_engine.detail.builder import build_detail_view
from crypto_probability_engine.detail.chances import build_chances, build_snapshot_chances
from crypto_probability_engine.detail.decision_brief import (
    HEURISTIC_METHOD,
    REFERENCE_METHOD,
    build_decision_brief,
    build_horizon_context,
    reference_display,
)
from crypto_probability_engine.detail.decision_synthesis import build_decision_synthesis
from crypto_probability_engine.detail.decision_view import build_decision_view
from crypto_probability_engine.detail.first_screen import build_first_screen
from crypto_probability_engine.detail.frontend_display import build_frontend_display
from crypto_probability_engine.detail.risk_line import build_risk_line, unavailable_risk_line
from crypto_probability_engine.gates.composite import apply_skill_gate
from crypto_probability_engine.news.contract import build_news_blocks
from crypto_probability_engine.normalizers.bar_time import bar_close, horizon_end
from crypto_probability_engine.normalizers.symbols import (
    NormalizedSymbol,
    SymbolNormalizationError,
    normalize_symbol,
)
from crypto_probability_engine.oos.pair_context import (
    OOS_PREDICTION_ORIGIN,
    OOSArm,
    OOSPairContext,
    PairInvalidError,
    PairTarget,
    is_oos_run_id,
)
from crypto_probability_engine.persistence.derivatives_snapshot import (
    build_derivatives_snapshot,
)
from crypto_probability_engine.persistence.feature_snapshot import build_feature_snapshot
from crypto_probability_engine.persistence.note_writes import NOTE_TABLES, send_notes
from crypto_probability_engine.persistence.prediction_origin import (
    DEFAULT_PREDICTION_ORIGIN,
    PredictionOrigin,
    validate_prediction_origin,
)
from crypto_probability_engine.persistence.repository import (
    ForecastBundleWrite,
    OOSArmIdentityConflict,
    PersistenceRepository,
    PredictionBundleWrite,
    PredictionWriteStatus,
    SupabaseRestRepository,
)
from crypto_probability_engine.persistence.run_store import InMemoryRunStore
from crypto_probability_engine.persistence.store_question import ask_after_a_failure
from crypto_probability_engine.quant.pipeline import run_quant_pipeline, stable_hash
from crypto_probability_engine.quant.shares_constants import load_shares_constants
from crypto_probability_engine.quant.shares_estimator import SharesInput
from crypto_probability_engine.quant_ng.pipeline_ng import run_pipeline_ng, run_pipeline_reference
from crypto_probability_engine.quant_ng.reference_pooled import (
    NAMED_CELLS,
    REFERENCE_METHODOLOGY_VERSION,
    PooledReferenceUnavailable,
    bars_required,
)
from crypto_probability_engine.quant_ng.registry import SCHEMA_ID, SLOT_POLICY, Refusal
from crypto_probability_engine.quant_ng.windows import WindowUnavailable, acquire_window
from crypto_probability_engine.quant_v2.contract import build_quant_v2_shadow
from crypto_probability_engine.targets.contract_v1 import TARGET_VERSION_V1, VENUE_LABELS, stamp_v1
from crypto_probability_engine.telemetry.events import (
    CURRENT_PROVIDER_STATS,
    CURRENT_REQUEST_ID,
    CURRENT_STAGE_MS,
    PROVIDER_FIELDS,
    STAGE_FIELDS,
    emit,
    new_provider_stats,
)
from crypto_probability_engine.validation.market_data import (
    DataValidationError,
    validate_market_snapshot,
)

_PERSISTENCE_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ucpe-persist")
# OFF by owner R3a (2026-11-04). Turning this on is activation: a reviewed code change, then T3/T4.
# No environment variable, setting, header or request parameter reads or sets it.
NG_PIPELINE_ENABLED = False
LEAN_REFERENCE_ENABLED = True
# Display only, after hashing and forecast construction.
RISK_LINE_ENABLED = True
# Display only, after hashing and forecast construction.
CHANCES_ENABLED = True


def _ensure_exclusive_pipeline_switches(ng_enabled: bool, lean_reference_enabled: bool) -> None:
    if ng_enabled and lean_reference_enabled:
        raise RuntimeError("NG pipeline and lean reference cannot both be enabled")


_ensure_exclusive_pipeline_switches(NG_PIPELINE_ENABLED, LEAN_REFERENCE_ENABLED)
NG_EMPTY_REGISTRY = {"schema": SCHEMA_ID, "slot_policy": SLOT_POLICY, "cells": []}
# One whole overview (5 coins x 6 timeframes) and one more coin: with fewer places, the answers of
# one press came faster than two workers could save them, and the rest was refused.
_MAX_IN_FLIGHT_PERSISTENCE_JOBS = 36
_PERSISTENCE_ADMISSION = threading.BoundedSemaphore(_MAX_IN_FLIGHT_PERSISTENCE_JOBS)
# How long a stopping app waits for the saves it has accepted (finish_waiting_saves).
SAVE_FINISH_SECONDS = 20.0
# The accepted saves that have not finished, each with its repository; and the repositories whose
# app is stopping: the id of each, and how many analyses have lost notes to the stop.
_UNFINISHED_SAVES: dict[Future, PersistenceRepository] = {}
_STOPPING_REPOSITORIES: dict[int, int] = {}
_UNFINISHED_SAVES_LOCK = threading.Lock()
_PENDING_PREDICTION_ROWS: dict[str, dict] = {}
_PENDING_FEATURE_SNAPSHOT_ROWS: dict[str, dict | None] = {}
_PENDING_DERIVATIVES_SNAPSHOT_ROWS: dict[str, dict | None] = {}
_PENDING_DERIVATIVES_SNAPSHOT_REQUIRED: dict[str, bool] = {}
_PENDING_PREDICTION_LOCK = threading.Lock()
_ALLOWED_DERIVATIVES_METHODOLOGY_VERSIONS = frozenset(
    {
        METHODOLOGY_VERSION_V0,
        METHODOLOGY_VERSION_V1,
    }
)
# The app clock of the tc-v1 stamp (core_computed_at_utc, issued_at_utc). Tests freeze it: stamp_v1
# checks I3 (horizon_end_utc > issued_at_utc), so whether a row is stamped depends on "now".
_stamp_clock = utc_now


def _reference_history_adapter(settings):
    """Use Binance's ordinary public adapter and its shared HTTP client policy."""
    return BinancePublicAdapter(settings=settings)


@dataclass(frozen=True)
class PersistenceWork:
    run_summary: dict
    timeframe_result: dict
    provider_observations: tuple[dict, ...]
    reference_served: bool = False
    news_items: tuple[dict, ...] = ()
    news_clusters: tuple[dict, ...] = ()
    news_evidence_links: tuple[dict, ...] = ()
    prediction_rows: tuple[dict, ...] = ()
    feature_snapshot_rows: tuple[dict, ...] = ()
    feature_snapshot_build_failed: bool = False
    derivatives_snapshot_rows: tuple[dict, ...] = ()
    derivatives_snapshot_build_failed: bool = False
    # Plan §8.1's required detail/history payload (a USER_REQUESTED analysis only). It is written
    # inside the confirmed persistence, before the bundle, so the receipt can speak for it.
    run_detail_row: dict | None = None


@dataclass(frozen=True)
class _PersistenceConfirmation:
    prediction: str | None
    feature_snapshot: str | None
    derivatives_snapshot: str | None
    overall: str
    background_status: str
    # Plan §8.1's receipt for the analysis's forecast bundles: SAVED, NOT_SAVED or COMMIT_UNKNOWN
    # (None when it has no bundle), with the reason when it is not SAVED.
    receipt: str | None = None
    receipt_reason: str | None = None
    # The table of the first small note that was not kept. For the event only.
    missing_note: str | None = None

    def public_result(self) -> dict[str, object]:
        return {
            "prediction": self.prediction,
            "feature_snapshot": self.feature_snapshot,
            "derivatives_snapshot": self.derivatives_snapshot,
            "overall": self.overall,
        }


def analyze_request(
    request: AnalysisRequest,
    *,
    settings: Settings,
    run_store: InMemoryRunStore,
    persistence_status: str = "STATELESS",
    prediction_origin: str = DEFAULT_PREDICTION_ORIGIN,
    deterministic_identity: bool = False,
    derivatives_methodology_version: str = METHODOLOGY_VERSION_V0,
    methodology_version: str = METHODOLOGY_VERSION,
    pair_context: OOSPairContext | None = None,
    arm: OOSArm | str | None = None,
) -> dict:
    return _analyze(
        request,
        settings=settings,
        run_store=run_store,
        persistence_status=persistence_status,
        prediction_origin=validate_prediction_origin(prediction_origin),
        deterministic_identity=deterministic_identity,
        derivatives_methodology_version=derivatives_methodology_version,
        methodology_version=methodology_version,
        pair_context=pair_context,
        arm=arm,
        record_prediction=True,
    )


def analyze_request_isolated(
    request: AnalysisRequest,
    *,
    settings: Settings,
    persistence_status: str = "STATELESS",
    derivatives_methodology_version: str = METHODOLOGY_VERSION_V0,
    methodology_version: str = METHODOLOGY_VERSION,
) -> dict:
    """The isolated analysis of the automation domain (F1).

    The same computation and the same response as ``analyze_request`` (less the human route's
    DecisionView, which it never builds), but with no prediction origin at all: no shared-cohort
    prediction row, no feature or derivatives snapshot, nothing handed to persistence and no
    run-store entry. It takes no origin, run store, OOS pair or cadence identity by
    construction, so an automated run can never be labelled with a cohort origin
    (USER_REQUESTED, CONTROLLED_SMOKE or SCHEDULED_SHADOW_EVIDENCE).
    """

    # It waits on no other request for its provider data (DP-B's single-flight is the human routes'
    # only): its retries, deadline and outcome mapping are its own, as before. Its connections come
    # from the process's shared pool (usually warm), so its timing is not identical to before.
    coalescing = PROVIDER_COALESCING.set(False)
    try:
        return _analyze(
            request,
            settings=settings,
            run_store=None,
            persistence_status=persistence_status,
            prediction_origin=None,
            deterministic_identity=False,
            derivatives_methodology_version=derivatives_methodology_version,
            methodology_version=methodology_version,
            pair_context=None,
            arm=None,
            record_prediction=False,
        )
    finally:
        PROVIDER_COALESCING.reset(coalescing)


def _is_owner_usdt_spot_analysis(symbol: NormalizedSymbol, *, user_spot_request: bool) -> bool:
    return user_spot_request and symbol.quote == "USDT"


def _analyze(
    request: AnalysisRequest,
    *,
    settings: Settings,
    run_store: InMemoryRunStore | None,
    persistence_status: str,
    prediction_origin: str | None,
    deterministic_identity: bool,
    derivatives_methodology_version: str,
    methodology_version: str,
    pair_context: OOSPairContext | None,
    arm: OOSArm | str | None,
    record_prediction: bool,
) -> dict:
    CURRENT_STAGE_MS.set(None)
    CURRENT_PROVIDER_STATS.set(new_provider_stats())
    if record_prediction:
        if prediction_origin is None or run_store is None:
            raise ValueError("A recorded analysis needs a prediction origin and a run store.")
    elif (
        prediction_origin is not None
        or run_store is not None
        or pair_context is not None
        or arm is not None
        or deterministic_identity
    ):
        raise ValueError(
            "An isolated analysis takes no prediction origin, run store, OOS pair or "
            "cadence identity."
        )
    if not isinstance(methodology_version, str) or not methodology_version:
        raise api_error(
            400,
            ErrorCode.SCHEMA_VALIDATION_FAILED,
            "Methodology version must be a non-empty string.",
        )
    if methodology_version not in {
        METHODOLOGY_VERSION,
        DISTRIBUTIONAL_METHODOLOGY_VERSION,
    }:
        raise api_error(
            400,
            ErrorCode.SCHEMA_VALIDATION_FAILED,
            "Unsupported methodology version.",
        )
    try:
        arm_context = _oos_arm_context(
            pair_context=pair_context,
            arm=arm,
            prediction_origin=prediction_origin,
            deterministic_identity=deterministic_identity,
        )
    except PairInvalidError as exc:
        raise api_error(
            400,
            ErrorCode.SCHEMA_VALIDATION_FAILED,
            str(exc),
        ) from exc
    if (
        not isinstance(derivatives_methodology_version, str)
        or derivatives_methodology_version
        not in _ALLOWED_DERIVATIVES_METHODOLOGY_VERSIONS
    ):
        raise api_error(
            400,
            ErrorCode.SCHEMA_VALIDATION_FAILED,
            "Unsupported derivatives methodology version.",
        )
    if request.asset_class == AssetClass.CRYPTO_PERP and not settings.enable_derivatives:
        raise api_error(
            400,
            ErrorCode.UNSUPPORTED_ASSET_CLASS,
            "CRYPTO_PERP requires explicit derivatives enablement.",
        )
    if request.asset_class != AssetClass.CRYPTO_SPOT:
        raise api_error(400, ErrorCode.UNSUPPORTED_ASSET_CLASS, "Unsupported asset class.")
    if request.timeframe not in DEFAULT_PHASE1A.timeframes:
        raise api_error(400, ErrorCode.SCHEMA_VALIDATION_FAILED, "Unsupported timeframe.")
    try:
        symbol = normalize_symbol(request.symbol)
    except SymbolNormalizationError as exc:
        raise api_error(400, ErrorCode.INVALID_SYMBOL, "Invalid or unsupported symbol.") from exc
    clock = _StageClock()
    user_spot_request = (
        record_prediction
        and prediction_origin == PredictionOrigin.USER_REQUESTED.value
        and arm_context is None
        and pair_context is None
        and not deterministic_identity
        and request.asset_class == AssetClass.CRYPTO_SPOT
    )
    chances_constants = (
        load_shares_constants()
        if CHANCES_ENABLED
        and _is_owner_usdt_spot_analysis(symbol, user_spot_request=user_spot_request)
        and settings.data_mode != "fixture"
        else None
    )
    use_long_candles = chances_constants is not None and request.timeframe in LONG_TIMEFRAMES
    pending_long_candles = None

    if arm_context is not None:
        if (
            arm_context.market_snapshot.normalized_symbol != symbol.display
            or arm_context.market_snapshot.timeframe != request.timeframe
        ):
            raise api_error(
                400,
                ErrorCode.SCHEMA_VALIDATION_FAILED,
                "OOS pair snapshot does not match the requested market and timeframe.",
            )
        snapshot = arm_context.market_snapshot
        provider_state = arm_context.provider_state
        data_quality = arm_context.data_quality
    else:
        if use_long_candles and settings.provider_priority[:1] == ("binance",):
            pending_long_candles = start_long_candles(
                symbol, request.timeframe, provider="binance", settings=settings
            )
        try:
            selection = select_market_data(symbol, request.timeframe, settings=settings)
        except ProviderSelectionError as exc:
            chances = None
            if chances_constants is not None and exc.code != ErrorCode.INVALID_SYMBOL:
                try:
                    chances = _refused_chances(
                        exc,
                        symbol,
                        request.timeframe,
                        chances_constants,
                        pending_long_candles,
                        settings,
                    )
                except Exception:
                    # The optional display must never change the refusal.
                    pass
            raise api_error(
                _status_for_selection_error(exc.code),
                exc.code,
                exc.message,
                provider_state_snapshot={
                    "provider_state": exc.provider_state,
                    "data_quality": exc.data_quality,
                },
                chances=chances,
            ) from exc

        snapshot = selection.snapshot
        provider_state = selection.provider_state
        data_quality = selection.data_quality
        if use_long_candles and (snapshot.provider != "binance" or pending_long_candles is None):
            pending_long_candles = start_long_candles(
                symbol, request.timeframe, provider=snapshot.provider, settings=settings
            )
    clock.lap("provider_ms")
    deterministic_run_id = (
        _deterministic_cadence_run_id(
            normalized_symbol=symbol.display,
            timeframe=request.timeframe,
            snapshot=snapshot,
        )
        if deterministic_identity
        else None
    )
    ng_serving = None
    reference_state = None
    use_ng_pipeline = (
        NG_PIPELINE_ENABLED and record_prediction and arm_context is None and pair_context is None
    )
    attempt_reference = (
        LEAN_REFERENCE_ENABLED and user_spot_request and methodology_version == METHODOLOGY_VERSION
    )
    if attempt_reference:
        cell = (symbol.display, request.timeframe)
        ref_version = REFERENCE_METHODOLOGY_VERSION

        def unavailable(reason: str) -> dict:
            return {
                "schema": "lean-reference-state.v1",
                "status": "UNAVAILABLE",
                "reason": reason,
                "methodology_version": ref_version,
                "served_methodology_version": METHODOLOGY_VERSION,
                "cell": {"symbol": symbol.display, "timeframe": request.timeframe,
                         "venue": snapshot.provider},
                "h_extended": {"status": "UNAVAILABLE", "reason": "NOT_MODELED"},
                "prediction_ledger": "HEURISTIC_COHORT",
            }

        if cell not in NAMED_CELLS:
            reference_state = unavailable("NOT_NAMED_CELL")
        elif snapshot.provider != "binance":
            reference_state = unavailable("VENUE_NOT_BINANCE")
        else:
            try:
                window = acquire_window(
                    snapshot,
                    symbol=symbol,
                    bars_required=bars_required(request.timeframe),
                    history_adapter=_reference_history_adapter(settings),
                    now_utc=_stamp_clock(),
                )
                reference_result = run_pipeline_reference(
                    snapshot, provider_state, window_candles=window.candles,
                    window_source=window.source.value,
                )
            except WindowUnavailable as exc:
                reference_state = unavailable(exc.reason.value)
            except PooledReferenceUnavailable as exc:
                reference_state = unavailable(exc.reason.value)
            else:
                quant_result = reference_result
                reference_state = {
                    "schema": "lean-reference-state.v1",
                    "status": "SERVED",
                    "reason": None,
                    "methodology_version": ref_version,
                    "served_methodology_version": ref_version,
                    "cell": {"symbol": symbol.display, "timeframe": request.timeframe,
                             "venue": snapshot.provider},
                    "h_extended": {"status": "UNAVAILABLE", "reason": "NOT_MODELED"},
                    "prediction_ledger": "NOT_RECORDED_BY_DESIGN",
                }
    if use_ng_pipeline:
        venue = VENUE_LABELS.get(snapshot.provider)
        if venue is None:
            ng_serving = {
                "schema": "quant-ng-serving.v1",
                "status": "UNAVAILABLE",
                "reason": "provider not mapped",
            }
        else:
            cell = {
                "symbol": snapshot.normalized_symbol,
                "venue": venue,
                "timeframe": request.timeframe,
                "horizon": DEFAULT_PHASE1A.h_primary_bars,
                "target_version": TARGET_VERSION_V1,
                "methodology_version": methodology_version,
            }
            try:
                ng_result = run_pipeline_ng(
                    snapshot,
                    provider_state,
                    registry=NG_EMPTY_REGISTRY,
                    cell=cell,
                    now=snapshot.as_of_utc,
                    methodology_version=methodology_version,
                )
            except (Refusal, ValueError) as exc:
                ng_serving = {
                    "schema": "quant-ng-serving.v1",
                    "status": "UNAVAILABLE",
                    "reason": str(exc),
                }
            else:
                quant_result = ng_result["result"]
                ng_serving = {
                    **ng_result["ng"],
                    "status": "SERVED_HIDDEN",
                    "h_extended_context": {"status": "UNAVAILABLE", "reason": "NOT_MODELED"},
                }
    if reference_state is None or reference_state["status"] == "UNAVAILABLE":
        if not use_ng_pipeline or ng_serving is None or ng_serving["status"] == "UNAVAILABLE":
            quant_result = run_quant_pipeline(
                snapshot,
                provider_state,
                methodology_version=methodology_version,
            )
    clock.lap("quant_ms")
    core_computed_at = _stamp_clock()
    skill_evidence = (
        arm_context.resolved_skill_evidence
        if arm_context is not None
        else _skill_evidence_for_analysis(request.timeframe)
    )
    gate_evidence, directional_evidence_hold = evidence_for_gate(skill_evidence)
    quant_result = _apply_skill_evidence_gate(
        quant_result,
        gate_evidence,
        directional_evidence_hold,
    )
    clock.lap("gate_ms")
    news_blocks = build_news_blocks(
        analysis_mode=request.analysis_mode,
        symbol=symbol.display,
        settings=settings,
    )
    clock.lap("news_ms")
    if arm_context is not None:
        run_id = arm_context.run_id
    elif deterministic_identity:
        if deterministic_run_id is None:
            raise _cadence_identity_error()
        run_id = deterministic_run_id
    else:
        run_id = f"run_{uuid4().hex}"
    served_reference = bool(reference_state and reference_state["status"] == "SERVED")
    methodology = REFERENCE_METHOD if served_reference else HEURISTIC_METHOD
    if reference_state is not None:
        reference_state["display"] = reference_display(
            reference_state, quant_result["horizon_timeout_state"]
        )
    horizon_context = build_horizon_context(request.timeframe, methodology=methodology)
    frontend_display = build_frontend_display(
        quant_result,
        news_blocks,
        request.analysis_mode.value,
        data_quality,
        horizon_context,
        skill_evidence=skill_evidence,
        descriptive_reference=served_reference,
        # OOS arms must remain byte-identical to base: section-5A persists analysis_hash.
        include_blocking_reasons=arm_context is None,
    )
    decision_brief = build_decision_brief(
        symbol=request.symbol,
        normalized_symbol=symbol.display,
        timeframe=request.timeframe,
        quant_result=quant_result,
        data_quality=data_quality,
        methodology=methodology,
    )
    decision_synthesis = build_decision_synthesis(
        timeframe=request.timeframe,
        quant_result=quant_result,
        data_quality=data_quality,
        provider_state=provider_state,
        decision_brief=decision_brief,
        methodology=methodology,
    )
    detail_view = build_detail_view(
        symbol=symbol.display,
        run_id=run_id,
        analysis_mode=request.analysis_mode.value,
        quant_result=quant_result,
        news_blocks=news_blocks,
        provider_state=provider_state,
        data_quality=data_quality,
        decision_brief=decision_brief,
        reference_state=reference_state,
    )
    clock.lap("present_ms")
    response = {
        "schema_version": settings.schema_version,
        "run_id": run_id,
        "symbol": request.symbol,
        "normalized_symbol": symbol.display,
        "asset_class": request.asset_class.value,
        "analysis_mode": request.analysis_mode.value,
        "timeframes": {
            "primary": request.timeframe,
            "trend": list(DEFAULT_PHASE1A.trend_timeframes),
            "H_primary_bars": DEFAULT_PHASE1A.h_primary_bars,
            "H_extended_bars": DEFAULT_PHASE1A.h_extended_bars,
            **horizon_context,
        },
        "as_of_utc": snapshot.as_of_utc.isoformat().replace("+00:00", "Z"),
        "provider_state": provider_state,
        "data_quality": data_quality,
        "market_features": quant_result["market_features"],
        "liquidity_state": quant_result["liquidity_state"],
        "execution_realism": quant_result["execution_realism"],
        "quant_compute_state": quant_result["quant_compute_state"],
        "epistemic_sufficiency_state": quant_result["epistemic_sufficiency_state"],
        "probability_state": quant_result["probability_state"],
        "horizon_timeout_state": quant_result["horizon_timeout_state"],
        "risk_arbiter_state": quant_result["risk_arbiter_state"],
        "tail_risk_state": quant_result["tail_risk_state"],
        "calibration_state": quant_result["calibration_state"],
        "macro_context": news_blocks["macro_context"],
        "micro_news_context": news_blocks["micro_news_context"],
        "news_addon_state": news_blocks["news_addon_state"],
        "news_evidence": news_blocks["news_evidence"],
        "news_materiality_state": news_blocks["news_materiality_state"],
        "event_horizon_state": news_blocks["event_horizon_state"],
        "narrative_state": news_blocks["narrative_state"],
        "novelty_surprise_state": news_blocks["novelty_surprise_state"],
        "source_confidence_state": news_blocks["source_confidence_state"],
        "information_state": news_blocks["information_state"],
        "catalyst_state": news_blocks["catalyst_state"],
        "score_stack": quant_result["score_stack"],
        "trend_summary": quant_result["trend_summary"],
        "decision_brief": decision_brief,
        "decision_synthesis": decision_synthesis,
        "frontend_display": frontend_display,
        "detail_view": detail_view,
        "gate_result": quant_result["gate_result"],
        "skill_evidence": skill_evidence,
        "debug": {
            "warnings": list(data_quality.get("warnings", [])),
            "news_influence": news_blocks["news_influence"],
            "analysis_hash_source": "backend_only",
            "persistence_status": persistence_status,
        },
        "analysis_hash": "",
    }
    if use_ng_pipeline:
        response["ng_serving"] = ng_serving
    if reference_state is not None:
        response["reference_state"] = reference_state
    if record_prediction and arm_context is None:
        # The one authoritative view (plan §14.1; owner rulings DP-A and DP-F), for every recorded
        # analysis; never for the isolated automation analysis or an OOS arm.
        response["decision_view"] = build_decision_view(
            timeframe=request.timeframe,
            snapshot=snapshot,
            data_quality=data_quality,
            provider_state=provider_state,
            quant_result=quant_result,
            decision_brief=decision_brief,
            skill_evidence=skill_evidence,
            primary_venue=settings.provider_priority[0] if settings.provider_priority else None,
            methodology=methodology,
            methodology_version=(
                reference_state["methodology_version"]
                if served_reference
                else methodology_version
            ),
        )
    response["analysis_hash"] = stable_hash(response)
    prediction_row = (
        _prediction_row(
            run_id=run_id,
            request_symbol=request.symbol,
            normalized_symbol=symbol.display,
            timeframe=request.timeframe,
            snapshot=snapshot,
            quant_result=quant_result,
            data_quality=data_quality,
            provider_state=provider_state,
            prediction_origin=prediction_origin,
            arm=arm_context.arm if arm_context is not None else None,
            target=arm_context.target if arm_context is not None else None,
            methodology_version=methodology_version,
        )
        if record_prediction and not (reference_state and reference_state["status"] == "SERVED")
        else None
    )
    response["quant_v2"] = build_quant_v2_shadow(
        quant_result=quant_result,
        snapshot=snapshot,
        provider_state=provider_state,
        symbol=request.symbol,
        normalized_symbol=symbol.display,
        timeframe=request.timeframe,
        enabled=QUANT_V2_SHADOW_ENABLED,
    )
    response["derivatives_intelligence"] = build_derivatives_intelligence(
        normalized_symbol=symbol.display,
        core_prediction_as_of_utc=snapshot.as_of_utc,
        enabled=settings.enable_derivatives_intel,
        rate_limit_per_min=settings.provider_rate_limit_per_min,
        methodology_version=derivatives_methodology_version,
    )
    served_reference = bool(reference_state and reference_state["status"] == "SERVED")
    feature_snapshot_row = (
        build_feature_snapshot(prediction_row, response["quant_v2"])
        if record_prediction and not served_reference
        else None
    )
    if (
        RISK_LINE_ENABLED
        and user_spot_request
        and request.timeframe == "4H"
        and symbol.quote == "USDT"
    ):
        epistemic_action = quant_result["epistemic_sufficiency_state"].get("action")
        is_live_data = data_quality.get("is_live_data")
        try:
            block = build_risk_line(
                snapshot=snapshot,
                base_asset=symbol.base,
                epistemic_action=epistemic_action,
                is_live_data=is_live_data,
            )
            response["risk_line"] = RiskLine.model_validate(block)
        except Exception:
            response["risk_line"] = unavailable_risk_line("IMPLAUSIBLE_SCALE")
    if user_spot_request and "decision_view" in response:
        try:
            screen = build_first_screen(
                decision_view=response["decision_view"],
                snapshot_provider=snapshot.provider,
                providers=provider_state.get("providers") or {},
                action=frontend_display["disposition"],
                probability_type=decision_brief["probability_type"],
                cross_provider_checks=provider_state.get("cross_provider_checks") or (),
                last_closed_utc=(
                    snapshot.candles[-1].close_time_utc if snapshot.candles else None
                ),
            )
            if screen is not None:
                response["first_screen"] = FirstScreen.model_validate(screen)
        except Exception:
            # This optional presentation must never prevent delivery of the analysis.
            response.pop("first_screen", None)
        try:
            response["board_display"] = BoardDisplay.model_validate(
                build_board_display(
                    candles=snapshot.candles,
                    timeframe=request.timeframe,
                    tail_risk_state=quant_result["tail_risk_state"],
                    hard_blocks=quant_result["gate_result"]["hard_blocks"],
                    epistemic_action=quant_result["epistemic_sufficiency_state"].get("action"),
                    is_live_data=data_quality.get("is_live_data"),
                    # Only a 4H analysis has a loss line, and only an available one a figure.
                    loss_pct_1dp=getattr(response.get("risk_line"), "loss_pct_1dp", None),
                )
            )
        except Exception:
            # Nor must this one.
            response.pop("board_display", None)
    validated = AnalysisResponse.model_validate(response).model_dump(
        mode="json", exclude={"chances"}
    )
    if "decision_view" not in response:
        # No view, no key: the automation analysis and OOS arms carry no decision_view at all.
        validated.pop("decision_view", None)
    if "ng_serving" not in response:
        validated.pop("ng_serving", None)
    if "reference_state" not in response:
        validated.pop("reference_state", None)
    if "risk_line" not in response:
        validated.pop("risk_line", None)
    if "first_screen" not in response:
        validated.pop("first_screen", None)
    if "board_display" not in response:
        validated.pop("board_display", None)
    derivatives_block = validated["derivatives_intelligence"]
    derivatives_snapshot_required = derivatives_block["block_status"] in {
        "ACTIVE",
        "DEGRADED",
        "UNAVAILABLE",
    }
    try:
        derivatives_snapshot_row = (
            build_derivatives_snapshot(
                prediction_row,
                derivatives_block,
            )
            if record_prediction and not served_reference
            else None
        )
    except Exception:
        derivatives_snapshot_row = None
    # tc-v1 stamp, after every artifact that reads the row: the response, analysis_hash,
    # detail_view and both snapshots are already built and never see it. Never for an OOS arm or a
    # SCHEDULED_SHADOW_EVIDENCE row (the arms and the cadence); validate_v1 refuses them too.
    if (
        prediction_row is not None
        and arm_context is None
        and prediction_origin != OOS_PREDICTION_ORIGIN
    ):
        prediction_row = stamp_v1(
            prediction_row,
            snapshot_provider=snapshot.provider,
            core_computed_at=core_computed_at,
            issued_at=_stamp_clock(),
        )
    if prediction_row is not None:
        _remember_prediction_persistence(
            run_id,
            prediction_row,
            feature_snapshot_row,
            derivatives_snapshot_row,
            derivatives_snapshot_required=derivatives_snapshot_required,
        )
    validated["detail_view"]["debug_lite"]["persistence_status"] = persistence_status
    if chances_constants is not None:
        try:
            block = build_snapshot_chances(
                snapshot=snapshot,
                long_candles=pending_long_candles.result() if pending_long_candles else None,
                constants=chances_constants,
                base_asset=symbol.base,
                no_judgement=quant_result["epistemic_sufficiency_state"].get("action") != "ALLOW",
                round_trip_cost_frac=quant_result["execution_realism"]["round_trip_cost_frac"],
            )
            if block is not None:
                validated["chances"] = Chances.model_validate(block).model_dump(mode="json")
        except Exception:
            validated.pop("chances", None)
    if run_store is not None:
        run_store.put(run_id, validated, prediction_origin=prediction_origin)
    CURRENT_STAGE_MS.set(clock.finish())
    return validated


class _StageClock:
    """Wall-clock milliseconds per analysis stage (plan §9.4). It reads the clock only, so it can
    never change an analysis; the timings travel in telemetry, never in the payload."""

    def __init__(self) -> None:
        self.started = self.mark = time.perf_counter()
        self.ms: dict[str, float] = {}

    def lap(self, stage: str) -> None:
        now = time.perf_counter()
        self.ms[stage] = (now - self.mark) * 1000
        self.mark = now

    def finish(self) -> dict[str, float]:
        self.ms["total_ms"] = (time.perf_counter() - self.started) * 1000
        return self.ms


def _skill_evidence_for_analysis(timeframe: str) -> dict:
    try:
        return get_cached_skill_evidence(timeframe)
    except Exception:
        return insufficient_skill_evidence()


def _oos_arm_context(
    *,
    pair_context: OOSPairContext | None,
    arm: OOSArm | str | None,
    prediction_origin: str,
    deterministic_identity: bool,
):
    if pair_context is None and arm is None:
        return None
    if pair_context is None or arm is None:
        raise PairInvalidError("OOS pair context and arm must be supplied together.")
    if deterministic_identity:
        raise PairInvalidError("OOS identity cannot use the derivatives cadence identity.")
    if prediction_origin != pair_context.prediction_origin:
        raise PairInvalidError(
            "OOS pairs require SCHEDULED_SHADOW_EVIDENCE origin."
        )
    return pair_context.for_arm(arm)


def _apply_skill_evidence_gate(
    quant_result: dict,
    skill_evidence: dict,
    directional_evidence_hold: dict[str, object] | None = None,
) -> dict:
    gate = dict(
        apply_skill_gate(
            quant_result.get("gate_result") or {},
            skill_state=skill_evidence,
        )
    )
    if directional_evidence_hold is not None:
        gate["directional_evidence_hold"] = dict(directional_evidence_hold)
    score = dict(quant_result.get("score_stack") or {})
    forced_disposition = gate.get("forced_score_disposition")
    if forced_disposition:
        score["disposition"] = forced_disposition
    return {
        **quant_result,
        "score_stack": score,
        "gate_result": gate,
    }


def _status_for_selection_error(code: ErrorCode) -> int:
    if code == ErrorCode.DATA_CONFLICT:
        return 409
    if code == ErrorCode.INVALID_SYMBOL:
        return 400
    return 503


def _refused_chances(
    exc: ProviderSelectionError,
    symbol: NormalizedSymbol,
    timeframe: str,
    constants: dict,
    pending_long_candles: PendingLongCandles | None,
    settings: Settings,
) -> Chances | None:
    availability = exc.data_quality.get("symbol_availability") or exc.provider_state.get(
        "symbol_availability"
    )
    if availability == "UNSUPPORTED":
        return None
    listed = availability not in {None, "TO_VERIFY"}
    # Binance's candles count when both exchanges refuse; an answer without a candle never wins.
    snapshot = max(
        exc.refused,
        key=lambda refused: (bool(refused.candles), refused.provider == "binance"),
        default=None,
    )
    if snapshot is not None and snapshot.provider == "okx" and snapshot.candles:
        pending_long_candles = start_long_candles(
            symbol, timeframe, provider="okx", settings=settings
        )
    long = pending_long_candles.result() if pending_long_candles else None
    if long is not None and long.candles and (snapshot is None or not snapshot.candles):
        # The candles came, another part of the exchange's answer (its order book) did not. Not
        # those of a pair that stopped trading: the coin may go on at another price elsewhere.
        now = _stamp_clock()
        next_close = bar_close(long.candles[-1].close_time_utc, timeframe)
        if now < next_close + OLD_AFTER_THE_NEXT_CLOSE:
            snapshot = MarketSnapshot(
                provider=long.provider,
                normalized_symbol=symbol.display,
                timeframe=timeframe,
                # Only the end of the window: the check above met no hole in these candles.
                candles=long.candles[-1:],
                order_book=None,
                as_of_utc=now,
            )
    if snapshot is not None and (snapshot.candles or listed):
        failure = (exc.data_quality.get("provider_failures") or {}).get(snapshot.provider, "")
        stale = exc.code == ErrorCode.STALE_CANDLES or failure.partition(":")[0] == "STALE_CANDLES"
        block = build_snapshot_chances(
            snapshot=snapshot,
            long_candles=long,
            constants=constants,
            base_asset=symbol.base,
            no_judgement=True,
            stale=stale,
        )
    elif listed:
        block = build_chances(
            request=SharesInput(
                timeframe=timeframe,
                request_time_ms=int(_stamp_clock().timestamp() * 1000),
                request_price=None,
                band=0.002,
                venue="OKX" if availability == "OKX_ONLY" else "BINANCE",
                pegged=f"{symbol.base}USDT" in constants["pegged"],
                short_request=False,
                rows=(),
                finer={},
            ),
            constants=constants,
            base_asset=symbol.base,
            no_spread=True,
            no_judgement=True,
        )
    else:
        return None
    return Chances.model_validate(block) if block is not None else None


def _deterministic_cadence_run_id(
    *,
    normalized_symbol: str,
    timeframe: str,
    snapshot,
) -> str:
    try:
        canonical_symbol = normalize_symbol(normalized_symbol).display
    except (SymbolNormalizationError, TypeError, ValueError) as exc:
        raise _cadence_identity_error() from exc
    if (
        not normalized_symbol
        or canonical_symbol != normalized_symbol
        or timeframe not in TIMEFRAME_SECONDS
    ):
        raise _cadence_identity_error()
    try:
        validate_market_snapshot(snapshot, min_bars=min_history_for(timeframe))
        candles = tuple(getattr(snapshot, "candles", ()) or ())
        reference_candle = candles[-1]
        reference_close = reference_candle.close_time_utc
        snapshot_as_of = snapshot.as_of_utc
        snapshot_symbol = str(snapshot.normalized_symbol)
        snapshot_timeframe = str(snapshot.timeframe)
    except (AttributeError, DataValidationError, IndexError, TypeError, ValueError) as exc:
        raise _cadence_identity_error() from exc
    if (
        snapshot_symbol != normalized_symbol
        or snapshot_timeframe != timeframe
        or not _is_utc_datetime(reference_close)
        or not _is_utc_datetime(snapshot_as_of)
        or reference_close > snapshot_as_of
    ):
        raise _cadence_identity_error()
    try:
        reference_close_utc = _iso_utc(reference_close)
    except (AttributeError, TypeError, ValueError) as exc:
        raise _cadence_identity_error() from exc
    material = "|".join(
        (
            "derivatives-evidence-cadence-v1",
            MODEL_VERSION,
            METHODOLOGY_VERSION,
            normalized_symbol,
            timeframe,
            reference_close_utc,
        )
    )
    digest = hashlib.sha256(material.encode("utf-8")).hexdigest()
    return f"cadence-{digest[:32]}"


def _cadence_identity_error():
    return api_error(
        400,
        ErrorCode.SCHEMA_VALIDATION_FAILED,
        "Deterministic cadence identity requires a validated fully closed candle.",
    )


def _is_utc_datetime(value: object) -> bool:
    return bool(
        isinstance(value, datetime)
        and value.tzinfo is not None
        and value.utcoffset() is not None
        and value.utcoffset() == timedelta(0)
    )


def current_persistence_status(repository: PersistenceRepository | None) -> str:
    if repository is None:
        return "STATELESS"
    try:
        return repository.persistence_status()
    except Exception:
        mark_unavailable = getattr(repository, "mark_unavailable", None)
        if callable(mark_unavailable):
            mark_unavailable()
        return "UNAVAILABLE"


def schedule_best_effort_persist(
    background_tasks: BackgroundTasks,
    repository: PersistenceRepository | None,
    payload: dict,
    *,
    prediction_origin: str,
) -> str:
    from crypto_probability_engine.persistence.prediction_origin import PredictionOrigin
    from crypto_probability_engine.utils.sanitize import sanitize_for_export

    status = current_persistence_status(repository)
    user_requested = prediction_origin == PredictionOrigin.USER_REQUESTED.value
    if repository is None:
        if user_requested:
            _open_save_receipt(payload, status)
        return status
    work = _persistence_work(payload, status)
    if user_requested and callable(getattr(repository, "save_run_detail", None)):
        work = replace(
            work,
            run_detail_row={
                "run_id": payload["run_id"],
                "analysis_hash": payload.get("analysis_hash"),
                "detail_payload": sanitize_for_export(payload["detail_view"]),
            },
        )
    if user_requested:
        _open_save_receipt(payload, status)
    background_tasks.add_task(_submit_persistence_work, repository, work)
    return status


def _open_save_receipt(payload: dict, status: str) -> None:
    """Open a USER_REQUESTED run's save receipt as its save is scheduled (api/save_receipt.py).

    Without a durable store nothing will be retained, and that is known now. Never raises;
    changes no status.
    """

    try:
        run_id = payload.get("run_id")
        if isinstance(run_id, str) and run_id:
            _save_receipt.SAVE_RECEIPTS.open(
                run_id,
                _save_receipt.NOT_RETAINED if status == "STATELESS" else _save_receipt.PENDING,
            )
    except Exception:
        return


def _settle_save_receipt(work: PersistenceWork, state: str) -> None:
    """Settle the run's save receipt, if one is open. Never raises; changes no status."""

    try:
        _save_receipt.SAVE_RECEIPTS.settle(work.run_summary.get("run_id"), state)
    except Exception:
        return


def _submit_persistence_work(repository: PersistenceRepository, work: PersistenceWork) -> None:
    admission = _PERSISTENCE_ADMISSION
    if id(repository) in _STOPPING_REPOSITORIES or not admission.acquire(blocking=False):
        # Never sent: the save queue is full, or the app is stopping. That says nothing about the
        # store, so its status is left alone: marking it unavailable made the saves already waiting
        # fail as well.
        _settle_save_receipt(work, _save_receipt.FAILED)
        _emit_persistence_event("persistence_admission_refused", work, repository)
        return
    try:
        submitted = _PERSISTENCE_EXECUTOR.submit(
            _run_persistence_work_with_permit,
            work,
            repository,
            admission,
        )
        if isinstance(submitted, Future):
            with _UNFINISHED_SAVES_LOCK:
                _UNFINISHED_SAVES[submitted] = repository
            submitted.add_done_callback(_forget_save)
    except Exception as exc:
        # This process could not start the save. Again nothing about the store: see above.
        admission.release()
        _settle_save_receipt(work, _save_receipt.FAILED)
        _emit_persistence_event(
            "persistence_submit_failed", work, repository, error_class=type(exc).__name__
        )


def _forget_save(finished: Future) -> None:
    with _UNFINISHED_SAVES_LOCK:
        _UNFINISHED_SAVES.pop(finished, None)


async def finish_waiting_saves(
    repository: PersistenceRepository, timeout_seconds: float = SAVE_FINISH_SECONDS
) -> None:
    """Before an app closes its store: take no new save for it, and let the accepted ones finish.

    Without it, a restart just after a press loses every analysis that still waits. The price: from
    now on no note is sent, so the analyses that still wait are stored without their notes. Their
    run, detail and forecast are what the time is for, and with news 30 notes stand before each.

    It waits in a thread, so the event loop goes on, and not at all when nothing waits. What is left
    after the time meets a closed store and fails at once, with its receipt. It holds no place in
    the queue, and the stop ends with it: another app in this process saves as before. Never raises.
    """

    _STOPPING_REPOSITORIES[id(repository)] = 0
    try:
        with _UNFINISHED_SAVES_LOCK:
            waiting = [save for save, store in _UNFINISHED_SAVES.items() if store is repository]
        if not waiting:
            return
        started = time.perf_counter()
        _done, left = await asyncio.to_thread(wait_for_futures, waiting, timeout_seconds)
        emit(
            "persistence_shutdown",
            repository=type(repository).__name__,
            saves_waited_for=len(waiting),
            saves_left=len(left),
            saves_without_notes=_STOPPING_REPOSITORIES[id(repository)],
            duration_ms=(time.perf_counter() - started) * 1000,
        )
    except Exception:
        return
    finally:
        _STOPPING_REPOSITORIES.pop(id(repository), None)


def _stop_cuts_notes(repository: PersistenceRepository) -> bool:
    """Whether the app of this repository is stopping. Counts the analysis that asks, once."""

    with _UNFINISHED_SAVES_LOCK:
        if id(repository) not in _STOPPING_REPOSITORIES:
            return False
        _STOPPING_REPOSITORIES[id(repository)] += 1
        return True


def _run_persistence_work_with_permit(
    work: PersistenceWork,
    repository: PersistenceRepository,
    admission: threading.BoundedSemaphore,
) -> str:
    try:
        _ask_the_store(work, repository)
        return _best_effort_persist(work, repository)
    finally:
        admission.release()


def _ask_the_store(work: PersistenceWork, repository: PersistenceRepository) -> None:
    """Before a waiting save would be refused by an open circuit: persistence/store_question.py.

    Also while the app is stopping. It can lengthen the stop, by one read for each failure, but only
    inside the time that the stop has anyway, and that time is there for the saves that wait.
    """

    started = time.perf_counter()
    answered = ask_after_a_failure(repository)
    if answered is not None:
        _emit_persistence_event(
            "persistence_store_asked",
            work,
            repository,
            store_answered=answered,
            duration_ms=(time.perf_counter() - started) * 1000,
        )


def _best_effort_persist(
    work: PersistenceWork,
    repository: PersistenceRepository | None,
) -> str:
    started = time.perf_counter()
    try:
        confirmation = _persist_work_confirmed(work, repository)
    except Exception as exc:
        _settle_save_receipt(work, _save_receipt.FAILED)
        _emit_persistence_receipt(work, repository, started, None, type(exc).__name__)
        if work.prediction_rows:
            _reconcile_unknown_commits(work, repository, RECEIPT_COMMIT_UNKNOWN)
        raise
    # SAVED only for plan §8.1's SAVED receipt: the whole core, acknowledged. NOT_SAVED,
    # COMMIT_UNKNOWN and an analysis with no forecast bundle all read FAILED.
    _settle_save_receipt(
        work,
        _save_receipt.SAVED if confirmation.receipt == RECEIPT_SAVED else _save_receipt.FAILED,
    )
    _emit_persistence_receipt(work, repository, started, confirmation, None)
    _reconcile_unknown_commits(work, repository, confirmation.receipt)
    return confirmation.background_status


# WB3's R-1a: the unknown commits awaiting one strict read. Identities only, never a payload, so
# nothing here pretends durability (§8.1); what the process does not live to read stays
# COMMIT_UNKNOWN, honestly. S8, the owner's Option 1: "honest NOT_SAVED during the
# open-circuit/outage window; no payload retry, no durable outbox, no new HF dataset/secret."
# Beside it stands the owner's word of 2026-12-29 (persistence/store_question.py): after a failure
# the store is asked ONCE whether it still works; if so, the saves that wait are sent, none twice.
_UNKNOWN_COMMITS = _reconciliation.UnknownCommits()
_UNKNOWN_COMMITS_LOCK = threading.Lock()


def _reconcile_unknown_commits(
    work: PersistenceWork, repository: PersistenceRepository | None, receipt: str | None
) -> None:
    """R-1a (WB3): reconcile COMMIT_UNKNOWN by one strict read. Never raises; changes no status.

    A COMMIT_UNKNOWN joins the bounded list. After a SAVED receipt (the store answers, and its
    circuit is not open), each pending identity is read with the repository's read_core_strict,
    oldest first: only the database's answer decides it, and an unreadable store ends the round.
    Each final decision is a persistence_reconciled event. A repository without read_core_strict
    never takes part.
    """

    read = getattr(repository, "read_core_strict", None)
    if not callable(read):
        return
    try:
        now = time.monotonic()
        if receipt == RECEIPT_COMMIT_UNKNOWN:
            pending = _reconciliation.unknown_commit(work.run_summary, work.prediction_rows, now)
            if pending is None:
                return
            with _UNKNOWN_COMMITS_LOCK:
                evicted = _UNKNOWN_COMMITS.add(pending)
            if evicted is not None:
                expired = _reconciliation.Decision(
                    RECEIPT_COMMIT_UNKNOWN, _reconciliation.RECONCILE_EXPIRED, final=True
                )
                _emit_reconciled(evicted, repository, expired, reads=0)
            return
        if receipt != RECEIPT_SAVED or _circuit_open(repository):
            # The circuit may have opened since this core was saved: it would send no read at all.
            return
        with _UNKNOWN_COMMITS_LOCK:
            due = _UNKNOWN_COMMITS.due()
        for pending in due:
            answer = read(pending.run_id, pending.prediction_ids)
            stored = (
                _reconciliation.UNREADABLE if not isinstance(answer, dict)
                else _reconciliation.StoredCore(
                    run=answer.get("run"),
                    prediction_ids=frozenset(answer.get("prediction_ids") or ()),
                )
            )
            decision = _reconciliation.decide(pending, stored, now=now)
            with _UNKNOWN_COMMITS_LOCK:
                _UNKNOWN_COMMITS.apply(pending, decision)
            if decision.final:
                _emit_reconciled(pending, repository, decision, reads=1)
            if isinstance(stored, _reconciliation.Unreadable):
                return
    except Exception:
        return


def _emit_reconciled(
    pending: _reconciliation.UnknownCommit,
    repository: PersistenceRepository | None,
    decision: _reconciliation.Decision,
    *,
    reads: int,
) -> None:
    try:
        emit(
            "persistence_reconciled",
            run_id=pending.run_id,
            repository=type(repository).__name__ if repository is not None else None,
            receipt=decision.receipt,
            receipt_reason=decision.reason,
            attempts=pending.attempts + reads,
        )
    except Exception:
        return


def _emit_persistence_event(
    event: str,
    work: PersistenceWork,
    repository: PersistenceRepository | None,
    **fields: object,
) -> None:
    """One persistence event (plan §10). Never raises; changes no status."""

    try:
        emit(
            event,
            run_id=work.run_summary.get("run_id"),
            repository=type(repository).__name__ if repository is not None else None,
            **fields,
        )
    except Exception:
        return


def _emit_persistence_receipt(
    work: PersistenceWork,
    repository: PersistenceRepository | None,
    started: float,
    confirmation: _PersistenceConfirmation | None,
    error_class: str | None,
) -> None:
    """Plan §10's persistence receipt for one background save. Never raises; changes no status."""

    # A save that raised was attempted and never confirmed: its bundles can only be unknown.
    unconfirmed = (
        (RECEIPT_COMMIT_UNKNOWN, "UNCONFIRMED_EXCEPTION") if work.prediction_rows else (None, None)
    )
    try:
        _emit_persistence_event(
            "persistence_receipt",
            work,
            repository,
            prediction_rows=len(work.prediction_rows),
            overall=confirmation.overall if confirmation else None,
            background_status=confirmation.background_status if confirmation else None,
            prediction=confirmation.prediction if confirmation else None,
            feature_snapshot=confirmation.feature_snapshot if confirmation else None,
            derivatives_snapshot=confirmation.derivatives_snapshot if confirmation else None,
            receipt=confirmation.receipt if confirmation else unconfirmed[0],
            receipt_reason=confirmation.receipt_reason if confirmation else unconfirmed[1],
            missing_note=confirmation.missing_note if confirmation else None,
            duration_ms=(time.perf_counter() - started) * 1000,
            error_class=error_class,
        )
    except Exception:
        return


def record_analysis_event(payload: dict, *, prediction_origin: str) -> None:
    """Plan §10's `analysis_completed` event for one served analysis. Never raises; reads only."""

    try:
        summary = _run_summary(payload)
        emit(
            "analysis_completed",
            request_id=CURRENT_REQUEST_ID.get(),
            run_id=summary["run_id"],
            symbol=summary["normalized_symbol"],
            timeframe=summary["primary_timeframe"],
            prediction_origin=prediction_origin,
            data_source=summary["data_source"],
            is_live_data=summary["is_live_data"],
            persistence_status=summary["persistence_status"],
            **{key: value for key, value in (CURRENT_STAGE_MS.get() or {}).items()
               if key in STAGE_FIELDS},
            **{key: value for key, value in (CURRENT_PROVIDER_STATS.get() or {}).items()
               if key in PROVIDER_FIELDS},
        )
    except Exception:
        return


def persist_analysis_now(
    payload: dict,
    repository,
) -> dict[str, object]:
    """Synchronously persist approved analysis artifacts and confirm their statuses."""

    unavailable = {
        "prediction": None,
        "feature_snapshot": None,
        "derivatives_snapshot": None,
        "overall": "UNAVAILABLE",
    }
    if repository is None:
        return unavailable
    try:
        payload_copy = deepcopy(payload)
        work = _persistence_work(
            payload_copy,
            current_persistence_status(repository),
            consume_pending=False,
        )
        return _persist_work_confirmed(work, repository).public_result()
    except OOSArmIdentityConflict:
        raise
    except Exception:
        # This analysis could not be prepared for its save. What the store does is answered, and
        # marked where it must be, inside _persist_work_confirmed.
        return unavailable


def _persist_work_confirmed(
    work: PersistenceWork,
    repository: PersistenceRepository | None,
) -> _PersistenceConfirmation:
    if repository is None:
        absent = [(RECEIPT_NOT_SAVED, "NO_DURABLE_STORE")] * len(work.prediction_rows)
        return _PersistenceConfirmation(
            None, None, None, "UNAVAILABLE", "STATELESS",
            *_aggregate_receipt(absent, len(work.prediction_rows)),
        )
    prediction_confirmation: str | None = None
    feature_confirmation: str | None = None
    derivatives_confirmation: str | None = None
    auxiliary_unavailable = False
    unexpected_failure = False
    terminal_repository_unavailable = False
    # One receipt per forecast bundle, in order. `unsettled` is True while a bundle's write has
    # started and its receipt is not yet known, so a failure there can only be COMMIT_UNKNOWN.
    receipts: list[tuple[str, str | None]] = []
    unsettled = False
    # The notes follow the core whatever became of it, unless the run write itself raised.
    notes_due = False
    run_confirmation: str | None = None
    detail_confirmation: str | None = None
    # W-A (plan §8.1, migration 0017): with the forecast bundle function, the run identity and
    # the detail payload travel inside each non-OOS forecast bundle, in its one transaction. The
    # separate run upsert would overwrite a conflicting stored run before the bundle could refuse
    # it, so it is not sent then, and neither is the separate detail write.
    save_forecast = getattr(repository, "save_forecast_bundle", None)
    forecast = callable(save_forecast) and any(
        not str(row.get("prediction_id", "")).startswith("oosb-") for row in work.prediction_rows
    )
    try:
        statuses: list[str | None] = []
        if not forecast:
            run_confirmation = _status_text(repository.save_run(work.run_summary))
            statuses.append(run_confirmation)
        notes_due = True
        if work.run_detail_row is not None and not forecast:
            # Before the bundle, so a stored forecast is never left without its detail by ordering.
            # An open circuit means it would not be sent: it is known not stored.
            save_detail = getattr(repository, "save_run_detail", None)
            if _circuit_open(repository) or not callable(save_detail):
                detail_confirmation = _DETAIL_NOT_SENT
            else:
                detail_confirmation = _status_text(save_detail(work.run_detail_row))
        snapshot_rows = {
            str(row.get("prediction_id", "")): row for row in work.feature_snapshot_rows
        }
        derivatives_snapshot_rows = {
            str(row.get("prediction_id", "")): row
            for row in work.derivatives_snapshot_rows
        }
        snapshot_issue = work.feature_snapshot_build_failed
        derivatives_snapshot_issue = work.derivatives_snapshot_build_failed
        save_bundle = getattr(repository, "save_prediction_bundle", None)
        for prediction_row in work.prediction_rows:
            bundle_id = str(prediction_row.get("prediction_id", ""))
            if (forecast or callable(save_bundle)) and not bundle_id.startswith("oosb-"):
                # B9 (plan §8.1): the prediction and its snapshots in one transaction, or none;
                # with W-A, the run identity and the detail payload in that same transaction.
                snapshot_row = snapshot_rows.pop(bundle_id, None)
                derivatives_snapshot_row = derivatives_snapshot_rows.pop(bundle_id, None)
                incomplete = (
                    snapshot_row is None
                    or work.feature_snapshot_build_failed
                    or work.derivatives_snapshot_build_failed
                )
                if _circuit_open(repository):
                    # The repository would refuse it without sending it: skipping the call makes
                    # this receipt exact.
                    written = PredictionBundleWrite(PredictionWriteStatus.UNAVAILABLE)
                    receipts.append((RECEIPT_NOT_SAVED, "CIRCUIT_OPEN"))
                elif forecast:
                    unsettled = True
                    whole: ForecastBundleWrite = save_forecast(
                        work.run_summary,
                        prediction_row,
                        snapshot_row,
                        derivatives_snapshot_row,
                        work.run_detail_row,
                    )
                    written = whole.bundle
                    receipts.append(_bundle_receipt(written, incomplete=incomplete))
                    unsettled = False
                    run_confirmation = _merge_artifact_status(
                        run_confirmation, _core_row_status(whole.run)
                    )
                    if work.run_detail_row is not None:
                        detail_confirmation = _merge_artifact_status(
                            detail_confirmation, _core_row_status(whole.run_detail)
                        )
                else:
                    unsettled = True
                    written = save_bundle(prediction_row, snapshot_row, derivatives_snapshot_row)
                    receipts.append(_bundle_receipt(written, incomplete=incomplete))
                    unsettled = False
                prediction_status = _bundle_prediction_status(written.prediction)
                prediction_confirmation = _merge_artifact_status(
                    prediction_confirmation,
                    prediction_status,
                )
                statuses.append(prediction_status)
                snapshot_status = _status_text(written.feature_snapshot)
                if snapshot_status is not None:
                    feature_confirmation = _merge_artifact_status(
                        feature_confirmation,
                        snapshot_status,
                    )
                if snapshot_row is None or snapshot_status not in {
                    "INSERTED",
                    "IDENTICAL_DUPLICATE",
                }:
                    snapshot_issue = True
                derivatives_snapshot_status = _status_text(written.derivatives_snapshot)
                if derivatives_snapshot_status is not None:
                    derivatives_confirmation = _merge_artifact_status(
                        derivatives_confirmation,
                        derivatives_snapshot_status,
                    )
                if derivatives_snapshot_row is not None and derivatives_snapshot_status not in {
                    "INSERTED",
                    "IDENTICAL_DUPLICATE",
                }:
                    derivatives_snapshot_issue = True
                continue
            unsettled = True
            prediction_status = _status_text(repository.save_prediction(prediction_row))
            prediction_confirmation = _merge_artifact_status(
                prediction_confirmation,
                prediction_status,
            )
            statuses.append(prediction_status)
            if prediction_status not in {"OK", "STATELESS"}:
                receipts.append(_row_receipt(prediction_status, None, None, incomplete=False))
                unsettled = False
                continue
            prediction_id = str(prediction_row.get("prediction_id", ""))
            snapshot_row = snapshot_rows.pop(prediction_id, None)
            save_snapshot = getattr(repository, "save_feature_snapshot", None)
            row_snapshot_status: str | None = None
            row_derivatives_status: str | None = None
            row_incomplete = (
                work.feature_snapshot_build_failed or work.derivatives_snapshot_build_failed
            )
            if snapshot_row is None or not callable(save_snapshot):
                snapshot_issue = True
                row_incomplete = True
            else:
                snapshot_status = _status_text(save_snapshot(snapshot_row))
                row_snapshot_status = snapshot_status
                feature_confirmation = _merge_artifact_status(
                    feature_confirmation,
                    snapshot_status,
                )
                if snapshot_status not in {"INSERTED", "IDENTICAL_DUPLICATE"}:
                    snapshot_issue = True
            derivatives_snapshot_row = derivatives_snapshot_rows.pop(
                prediction_id, None
            )
            if derivatives_snapshot_row is not None:
                save_derivatives_snapshot = getattr(
                    repository, "save_derivatives_snapshot", None
                )
                if not callable(save_derivatives_snapshot):
                    derivatives_snapshot_issue = True
                    row_incomplete = True
                else:
                    derivatives_snapshot_status = _status_text(
                        save_derivatives_snapshot(derivatives_snapshot_row)
                    )
                    row_derivatives_status = derivatives_snapshot_status
                    derivatives_confirmation = _merge_artifact_status(
                        derivatives_confirmation,
                        derivatives_snapshot_status,
                    )
                    if derivatives_snapshot_status not in {
                        "INSERTED",
                        "IDENTICAL_DUPLICATE",
                    }:
                        derivatives_snapshot_issue = True
            receipts.append(_row_receipt(
                prediction_status, row_snapshot_status, row_derivatives_status,
                incomplete=row_incomplete,
            ))
            unsettled = False
        if snapshot_rows:
            snapshot_issue = True
        if derivatives_snapshot_rows:
            derivatives_snapshot_issue = True
    except OOSArmIdentityConflict:
        _save_notes(work, repository)
        raise
    except Exception:
        unexpected_failure = True
        snapshot_issue = True
        derivatives_snapshot_issue = True
        statuses = []
        if unsettled:
            receipts.append((RECEIPT_COMMIT_UNKNOWN, "UNCONFIRMED_EXCEPTION"))
    missing_note: str | None = None
    if notes_due:
        note_statuses, note_raised, missing_note = _save_notes(work, repository)
        statuses.extend(note_statuses)
        # It fails the save as a whole, never a receipt that the core has already earned.
        unexpected_failure = unexpected_failure or note_raised
    auxiliary_unavailable = any(status == "UNAVAILABLE" for status in statuses)
    persistence_unavailable = (
        unexpected_failure
        or auxiliary_unavailable
        or snapshot_issue
        or derivatives_snapshot_issue
    )
    if persistence_unavailable:
        if unexpected_failure:
            # An exception came out of a store call. A writer answers its store's failures with
            # UNAVAILABLE and has marked itself then; what still escapes may be an answer that it
            # could not read, so the store cannot be called well. A snapshot that was not built, or
            # that conflicts, says nothing about the store: it is told by this analysis's status,
            # receipt and event, and the analyses that wait are saved.
            _mark_repository_unavailable(repository)
        background_status = "UNAVAILABLE"
    else:
        try:
            background_status = _status_text(repository.persistence_status()) or "UNAVAILABLE"
            terminal_repository_unavailable = background_status == "UNAVAILABLE"
        except Exception:
            _mark_repository_unavailable(repository)
            background_status = "UNAVAILABLE"
            unexpected_failure = True

    prediction_succeeded = (
        prediction_confirmation in {"OK", "STATELESS"}
        or (
            not work.prediction_rows
            and work.run_detail_row is not None
            and work.reference_served
        )
    )
    if (
        unexpected_failure
        or auxiliary_unavailable
        or terminal_repository_unavailable
        or not prediction_succeeded
    ):
        overall = "UNAVAILABLE"
    elif snapshot_issue or derivatives_snapshot_issue:
        overall = "PARTIAL"
    else:
        overall = "OK"
    return _PersistenceConfirmation(
        prediction_confirmation,
        feature_confirmation,
        derivatives_confirmation,
        overall,
        background_status,
        *_core_receipt(
            *(
                (RECEIPT_SAVED, None)
                if (
                    not work.prediction_rows
                    and work.run_detail_row is not None
                    and work.reference_served
                )
                else _aggregate_receipt(receipts, len(work.prediction_rows))
            ),
            run=run_confirmation,
            detail=detail_confirmation,
            detail_required=work.run_detail_row is not None,
        ),
        missing_note=missing_note,
    )


def _save_notes(
    work: PersistenceWork, repository: PersistenceRepository
) -> tuple[list[str | None], bool, str | None]:
    """Send the small notes of one analysis, in their order: their statuses, whether one raised, and
    the table of the first one that was not kept.

    They are sent after the core (the run, the detail and every forecast bundle), so a note that
    fails never costs the forecast (audit finding F2, 2026-12-29). The REST writer sends them beside
    its circuit, so it never costs the analyses that wait either (persistence/note_writes.py). With
    the circuit already open no note is sent, so none is counted: what failed in the core speaks for
    the save. The first one is still named: the circuit may have opened after a core that was saved.
    A stopping app sends no more notes (finish_waiting_saves). Never raises.
    """

    statuses: list[str | None] = []
    raised = False
    notes = [
        ("save_timeframe_result", work.timeframe_result),
        *(("save_provider_observation", row) for row in work.provider_observations),
        *(("save_news_item", row) for row in work.news_items),
        *(("save_news_cluster", row) for row in work.news_clusters),
        *(("save_news_evidence_link", row) for row in work.news_evidence_links),
    ]
    if _circuit_open(repository):
        return statuses, raised, NOTE_TABLES[notes[0][0]]
    if isinstance(repository, SupabaseRestRepository):
        statuses.extend(send_notes(repository, notes, lambda: _stop_cuts_notes(repository)))
    else:
        try:
            for method, row in notes:
                if _stop_cuts_notes(repository):
                    statuses.append("UNAVAILABLE")
                    break
                statuses.append(_status_text(getattr(repository, method)(row)))
        except Exception:
            raised = True
    # One status for each note, in order. A note that raised has none, and is the next one.
    ends = [*statuses, "UNAVAILABLE"] if raised else statuses
    for (method, _row), status in zip(notes, ends, strict=False):
        if status == "UNAVAILABLE":
            return statuses, raised, NOTE_TABLES[method]
    return statuses, raised, None


def _status_text(status: object) -> str | None:
    if status is None:
        return None
    value = getattr(status, "value", status)
    return value if isinstance(value, str) else str(value)


def _merge_artifact_status(current: str | None, new: str | None) -> str | None:
    if current is None:
        return new
    return current if current == new else "UNAVAILABLE"


def _core_row_status(status: object) -> str:
    """W-A: the run identity's or the detail's outcome inside a forecast bundle, in the core
    receipt's vocabulary: OK when the call kept it, else UNAVAILABLE (refused, undone, unknown)."""

    return "OK" if _status_text(status) in _CONFIRMED_WRITES else "UNAVAILABLE"


def _bundle_prediction_status(status: object) -> str:
    """B9: a bundle's prediction outcome in the confirmation's vocabulary: OK, CONFLICT or
    UNAVAILABLE. A refused CONFLICT is never acknowledged."""

    text = _status_text(status)
    if text in {"INSERTED", "IDENTICAL_DUPLICATE"}:
        return "OK"
    return text if text == "CONFLICT" else "UNAVAILABLE"


# Plan §8.1's receipt states. A receipt speaks for the COMPLETE core: the forecast bundle (the
# prediction and every snapshot it requires) and, through _core_receipt, the run identity and the
# required detail payload around it.
# - SAVED only when all of it is confirmed stored.
# - NOT_SAVED only when it is known not to be stored complete.
# - COMMIT_UNKNOWN whenever a write was attempted and its outcome is not confirmed.
# It never claims more than was observed.
RECEIPT_SAVED = "SAVED"
RECEIPT_NOT_SAVED = "NOT_SAVED"
RECEIPT_COMMIT_UNKNOWN = "COMMIT_UNKNOWN"
_CONFIRMED_WRITES = frozenset({"INSERTED", "IDENTICAL_DUPLICATE"})


def _circuit_open(repository: object) -> bool:
    """True when the repository's circuit is OPEN, so it would refuse a write without sending it."""

    state = getattr(repository, "circuit_state", None)
    if not callable(state):
        return False
    try:
        return state() == "OPEN"
    except Exception:
        return False


def _bundle_receipt(written: PredictionBundleWrite, *, incomplete: bool) -> tuple[str, str | None]:
    """One bundle's receipt from the bundle function's answer (B9)."""

    if written.refused:
        return RECEIPT_NOT_SAVED, "CONFLICT"
    parts = [written.prediction, written.feature_snapshot, written.derivatives_snapshot]
    if all(_status_text(part) in _CONFIRMED_WRITES for part in parts if part is not None):
        return (RECEIPT_NOT_SAVED, "INCOMPLETE_BUNDLE") if incomplete else (RECEIPT_SAVED, None)
    return RECEIPT_COMMIT_UNKNOWN, "NO_CONFIRMATION"


def _row_receipt(
    prediction: str | None, snapshot: str | None, derivatives: str | None, *, incomplete: bool
) -> tuple[str, str | None]:
    """One bundle's receipt on the per-row path (OOS identities, the direct-Postgres writer).

    That path inherits its writers' semantics: their prediction insert does not compare content,
    so a silently ignored conflicting prediction can read as SAVED there (PERS-0 measures it).
    """

    if prediction == "STATELESS":
        return RECEIPT_NOT_SAVED, "NO_DURABLE_STORE"
    if prediction != "OK":
        return RECEIPT_COMMIT_UNKNOWN, "NO_CONFIRMATION"
    parts = [part for part in (snapshot, derivatives) if part is not None]
    if "CONFLICT" in parts:
        return RECEIPT_NOT_SAVED, "CONFLICT"
    if any(part not in _CONFIRMED_WRITES for part in parts):
        return RECEIPT_COMMIT_UNKNOWN, "NO_CONFIRMATION"
    return (RECEIPT_NOT_SAVED, "INCOMPLETE_BUNDLE") if incomplete else (RECEIPT_SAVED, None)


def _aggregate_receipt(
    receipts: list[tuple[str, str | None]], bundles: int
) -> tuple[str | None, str | None]:
    """The analysis's receipt: COMMIT_UNKNOWN if any bundle is unknown, else NOT_SAVED if any is
    not saved (a bundle never reached was NOT_ATTEMPTED), else SAVED. None without a bundle."""

    if bundles == 0:
        return None, None
    missing = max(0, bundles - len(receipts))
    padded = list(receipts) + [(RECEIPT_NOT_SAVED, "NOT_ATTEMPTED")] * missing
    for state in (RECEIPT_COMMIT_UNKNOWN, RECEIPT_NOT_SAVED):
        reasons = [reason for receipt, reason in padded if receipt == state]
        if reasons:
            return state, reasons[0]
    return RECEIPT_SAVED, None


# A detail payload never sent (an open circuit): known not stored, unlike an unconfirmed write.
_DETAIL_NOT_SENT = "NOT_SENT"


def _core_receipt(
    receipt: str | None,
    reason: str | None,
    *,
    run: str | None,
    detail: str | None,
    detail_required: bool,
) -> tuple[str | None, str | None]:
    """Plan §8.1's core bundle: the run identity, the forecast bundle and, for a USER_REQUESTED
    analysis, its required detail payload. A SAVED forecast bundle stays SAVED only when the run
    identity and that detail are confirmed too. On the W-B path both are written outside the
    bundle's transaction: an unconfirmed one may or may not have committed (COMMIT_UNKNOWN), and a
    detail never sent is known missing (NOT_SAVED). On the W-A path they are confirmed inside it."""

    if receipt != RECEIPT_SAVED:
        return receipt, reason
    if run != "OK":
        return RECEIPT_COMMIT_UNKNOWN, "RUN_UNCONFIRMED"
    if detail_required and detail == _DETAIL_NOT_SENT:
        return RECEIPT_NOT_SAVED, "INCOMPLETE_BUNDLE"
    if detail_required and detail != "OK":
        return RECEIPT_COMMIT_UNKNOWN, "DETAIL_UNCONFIRMED"
    return receipt, reason


def _mark_repository_unavailable(repository) -> None:
    mark_unavailable = getattr(repository, "mark_unavailable", None)
    if callable(mark_unavailable):
        try:
            mark_unavailable()
        except Exception:
            pass


def _remember_prediction_persistence(
    run_id: str,
    prediction_row: dict,
    feature_snapshot_row: dict | None,
    derivatives_snapshot_row: dict | None,
    *,
    derivatives_snapshot_required: bool,
) -> None:
    with _PENDING_PREDICTION_LOCK:
        prediction_value = dict(prediction_row)
        feature_value = (
            dict(feature_snapshot_row) if feature_snapshot_row is not None else None
        )
        derivatives_value = (
            dict(derivatives_snapshot_row)
            if derivatives_snapshot_row is not None
            else None
        )
        if str(prediction_row.get("prediction_id", "")).startswith("oosb-"):
            _append_pending(_PENDING_PREDICTION_ROWS, run_id, prediction_value)
            _append_pending(_PENDING_FEATURE_SNAPSHOT_ROWS, run_id, feature_value)
            _append_pending(
                _PENDING_DERIVATIVES_SNAPSHOT_ROWS, run_id, derivatives_value
            )
            _append_pending(
                _PENDING_DERIVATIVES_SNAPSHOT_REQUIRED,
                run_id,
                bool(derivatives_snapshot_required),
            )
        else:
            _PENDING_PREDICTION_ROWS[run_id] = prediction_value
            _PENDING_FEATURE_SNAPSHOT_ROWS[run_id] = feature_value
            _PENDING_DERIVATIVES_SNAPSHOT_ROWS[run_id] = derivatives_value
            _PENDING_DERIVATIVES_SNAPSHOT_REQUIRED[run_id] = bool(
                derivatives_snapshot_required
            )


def _append_pending(values: dict, run_id: str, value: object) -> None:
    existing = values.get(run_id)
    if isinstance(existing, list):
        existing.append(value)
    elif existing is None and run_id not in values:
        values[run_id] = [value]
    else:
        values[run_id] = [existing, value]


def _pop_prediction_persistence(
    payload: dict,
) -> tuple[list[dict], list[dict], bool, list[dict], bool]:
    return _prediction_persistence(payload, consume=True)


def _peek_prediction_persistence(
    payload: dict,
) -> tuple[list[dict], list[dict], bool, list[dict], bool]:
    return _prediction_persistence(payload, consume=False)


def _prediction_persistence(
    payload: dict,
    *,
    consume: bool,
) -> tuple[list[dict], list[dict], bool, list[dict], bool]:
    run_id = str(payload.get("run_id") or "")
    if not run_id:
        return [], [], False, [], False
    with _PENDING_PREDICTION_LOCK:
        prediction_value = _pending_value(
            _PENDING_PREDICTION_ROWS,
            run_id,
            consume=consume,
        )
        had_snapshot_marker = run_id in _PENDING_FEATURE_SNAPSHOT_ROWS
        feature_snapshot_value = _pending_value(
            _PENDING_FEATURE_SNAPSHOT_ROWS,
            run_id,
            consume=consume,
        )
        had_derivatives_marker = run_id in _PENDING_DERIVATIVES_SNAPSHOT_ROWS
        derivatives_snapshot_value = _pending_value(
            _PENDING_DERIVATIVES_SNAPSHOT_ROWS,
            run_id,
            consume=consume,
        )
        derivatives_required_value = _pending_value(
            _PENDING_DERIVATIVES_SNAPSHOT_REQUIRED,
            run_id,
            consume=consume,
            default=False,
        )
    prediction_rows = _pending_rows(prediction_value)
    feature_values = _pending_values(feature_snapshot_value)
    feature_snapshot_rows = [row for row in feature_values if row is not None]
    build_failed = bool(prediction_rows) and (
        not had_snapshot_marker
        or len(feature_values) != len(prediction_rows)
        or any(row is None for row in feature_values)
    )
    derivatives_values = _pending_values(derivatives_snapshot_value)
    derivatives_snapshot_rows = [row for row in derivatives_values if row is not None]
    derivatives_required = [bool(value) for value in _pending_values(derivatives_required_value)]
    derivatives_build_failed = bool(prediction_rows) and (
        not had_derivatives_marker
        or len(derivatives_values) != len(prediction_rows)
        or len(derivatives_required) != len(prediction_rows)
        or any(
            required and row is None
            for required, row in zip(
                derivatives_required, derivatives_values, strict=False
            )
        )
    )
    return (
        prediction_rows,
        feature_snapshot_rows,
        build_failed,
        derivatives_snapshot_rows,
        derivatives_build_failed,
    )


def _pending_value(
    values: dict,
    run_id: str,
    *,
    consume: bool,
    default=None,
):
    value = values.pop(run_id, default) if consume else values.get(run_id, default)
    return deepcopy(value)


def _pending_values(value: object) -> list:
    return value if isinstance(value, list) else [value]


def _pending_rows(value: object) -> list[dict]:
    return [row for row in _pending_values(value) if isinstance(row, dict)]


def _prediction_row(
    *,
    run_id: str,
    request_symbol: str,
    normalized_symbol: str,
    timeframe: str,
    snapshot,
    quant_result: dict,
    data_quality: dict,
    provider_state: dict,
    prediction_origin: str = DEFAULT_PREDICTION_ORIGIN,
    arm: OOSArm | str | None = None,
    target: PairTarget | None = None,
    methodology_version: str = METHODOLOGY_VERSION,
) -> dict | None:
    prediction_origin = validate_prediction_origin(prediction_origin)
    if arm is not None and prediction_origin != OOS_PREDICTION_ORIGIN:
        raise PairInvalidError("OOS arm rows require shadow-evidence origin.")
    if not data_quality.get("is_live_data"):
        return None
    if timeframe not in TIMEFRAME_SECONDS:
        return None
    candles = tuple(getattr(snapshot, "candles", ()) or ())
    if not candles:
        return None
    predicted_at_utc = _coerce_utc_datetime(snapshot.as_of_utc)
    reference_candle = candles[-1]
    if target is None:
        reference_close_utc = _coerce_utc_datetime(reference_candle.close_time_utc)
        reference_price = float(reference_candle.close)
        horizon_bars = int(DEFAULT_PHASE1A.h_primary_bars)
        horizon_end_utc = horizon_end(reference_close_utc, timeframe, horizon_bars)
        decision_band_frac = quant_result.get("execution_realism", {}).get(
            "round_trip_cost_frac"
        )
    else:
        reference_close_utc = target.reference_close_utc
        reference_price = target.reference_price
        horizon_bars = int(DEFAULT_PHASE1A.h_primary_bars)
        horizon_end_utc = target.horizon_end_utc
        decision_band_frac = target.decision_band_frac
    if reference_price <= 0.0 or reference_close_utc > predicted_at_utc:
        return None
    prediction_id = _prediction_id(run_id, timeframe, arm)
    horizon = quant_result.get("probability_state", {}).get("horizons", {}).get("H_primary", {})
    try:
        p_up_frac = float(horizon["p_up_frac"])
        p_down_frac = float(horizon["p_down_frac"])
        p_timeout_frac = float(horizon["p_timeout_frac"])
    except (KeyError, TypeError, ValueError):
        return None
    calibration = quant_result.get("calibration_state", {})
    epistemic = quant_result.get("epistemic_sufficiency_state", {})
    return {
        "prediction_id": prediction_id,
        "run_id": run_id,
        "operator_id": "operator",
        "symbol": request_symbol,
        "normalized_symbol": normalized_symbol,
        "timeframe": timeframe,
        "horizon_bars": horizon_bars,
        "predicted_at_utc": _iso_utc(predicted_at_utc),
        "reference_close_utc": _iso_utc(reference_close_utc),
        "reference_price": reference_price,
        "horizon_end_utc": _iso_utc(horizon_end_utc),
        "p_up_frac": p_up_frac,
        "p_down_frac": p_down_frac,
        "p_timeout_frac": p_timeout_frac,
        "decision_band_frac": decision_band_frac,
        "model_version": MODEL_VERSION,
        "methodology_version": methodology_version,
        "calibration_status": calibration.get(
            "calibration_status",
            DEFAULT_PHASE1A.calibration_status,
        ),
        "reliability_status": calibration.get(
            "reliability_status",
            DEFAULT_PHASE1A.reliability_status,
        ),
        "epistemic_sufficiency": epistemic.get("sufficiency_level"),
        "gate_action": quant_result.get("gate_result", {}).get("action"),
        "data_source": data_quality.get("data_source"),
        "is_live_data": True,
        "cross_provider_state": data_quality.get("cross_provider_state")
        or provider_state.get("cross_provider_state"),
        "prediction_origin": prediction_origin,
    }


def _prediction_id(run_id: str, timeframe: str, arm: OOSArm | str | None) -> str:
    if arm is None:
        return f"{run_id}:{timeframe}"
    try:
        resolved_arm = OOSArm(arm)
    except (TypeError, ValueError) as exc:
        raise PairInvalidError("OOS arm must be BASELINE or CANDIDATE.") from exc
    if not is_oos_run_id(run_id):
        raise PairInvalidError("Arm-suffixed prediction identity requires an OOS run.")
    return f"{run_id}:{timeframe}:{resolved_arm.value}"


def _coerce_utc_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _iso_utc(value: datetime) -> str:
    return _coerce_utc_datetime(value).isoformat().replace("+00:00", "Z")


def _persistence_work(
    payload: dict,
    persistence_status: str,
    *,
    consume_pending: bool = True,
) -> PersistenceWork:
    run_summary = _run_summary(payload)
    run_summary["persistence_status"] = persistence_status
    (
        prediction_rows,
        feature_snapshot_rows,
        snapshot_build_failed,
        derivatives_snapshot_rows,
        derivatives_snapshot_build_failed,
    ) = (
        _pop_prediction_persistence(payload)
        if consume_pending
        else _peek_prediction_persistence(payload)
    )
    return PersistenceWork(
        run_summary=run_summary,
        timeframe_result=_timeframe_result(payload),
        provider_observations=tuple(_provider_observations(payload)),
        reference_served=((payload.get("reference_state") or {}).get("status") == "SERVED"),
        news_items=tuple(_news_item_rows(payload)),
        news_clusters=tuple(_news_cluster_rows(payload)),
        news_evidence_links=tuple(_news_evidence_link_rows(payload)),
        prediction_rows=tuple(prediction_rows),
        feature_snapshot_rows=tuple(feature_snapshot_rows),
        feature_snapshot_build_failed=snapshot_build_failed,
        derivatives_snapshot_rows=tuple(derivatives_snapshot_rows),
        derivatives_snapshot_build_failed=derivatives_snapshot_build_failed,
    )


def _run_summary(payload: dict) -> dict:
    display = payload.get("frontend_display", {})
    data_quality = payload.get("data_quality", {})
    return {
        "run_id": payload.get("run_id"),
        "operator_id": "operator",
        "symbol": payload.get("symbol"),
        "normalized_symbol": payload.get("normalized_symbol"),
        "analysis_mode": payload.get("analysis_mode"),
        "asset_class": payload.get("asset_class"),
        "primary_timeframe": payload.get("timeframes", {}).get("primary"),
        "disposition": display.get("disposition"),
        "total_score": display.get("total_score"),
        "data_source": data_quality.get("data_source"),
        "is_live_data": bool(data_quality.get("is_live_data", False)),
        "persistence_status": payload.get("debug", {}).get("persistence_status", "STATELESS"),
        "analysis_hash": payload.get("analysis_hash"),
        "as_of_utc": payload.get("as_of_utc"),
    }


def _timeframe_result(payload: dict) -> dict:
    display = payload.get("frontend_display", {})
    return {
        "run_id": payload.get("run_id"),
        "timeframe": payload.get("timeframes", {}).get("primary"),
        "disposition": display.get("disposition"),
        "total_score": display.get("total_score"),
        "prob_up_pct": display.get("prob_up_pct"),
        "prob_down_pct": display.get("prob_down_pct"),
        "prob_timeout_pct": display.get("prob_timeout_pct"),
        "gate_action": payload.get("gate_result", {}).get("action"),
        "data_source": payload.get("data_quality", {}).get("data_source"),
        "is_live_data": bool(payload.get("data_quality", {}).get("is_live_data", False)),
    }


def _provider_observations(payload: dict) -> list[dict]:
    provider_state = payload.get("provider_state", {})
    data_quality = payload.get("data_quality", {})
    providers = provider_state.get("providers") or {}
    rows: list[dict] = []
    for provider, state in providers.items():
        warnings = state.get("warnings", []) if isinstance(state, dict) else []
        rows.append(
            {
                "run_id": payload.get("run_id"),
                "provider": provider,
                "provider_status": state.get("status") if isinstance(state, dict) else None,
                "active_provider": provider_state.get("active_provider"),
                "data_source": data_quality.get("data_source"),
                "is_live_data": bool(data_quality.get("is_live_data", False)),
                "warning_count": len(warnings),
            }
        )
    if not rows:
        rows.append(
            {
                "run_id": payload.get("run_id"),
                "provider": provider_state.get("active_provider") or "provider_selection",
                "provider_status": provider_state.get("status"),
                "active_provider": provider_state.get("active_provider"),
                "data_source": data_quality.get("data_source"),
                "is_live_data": bool(data_quality.get("is_live_data", False)),
                "warning_count": len(data_quality.get("warnings", [])),
            }
        )
    return rows


def _news_item_rows(payload: dict) -> list[dict]:
    run_id = payload.get("run_id")
    normalized_symbol = payload.get("normalized_symbol")
    contexts = (
        payload.get("macro_context", {}).get("items", []),
        payload.get("micro_news_context", {}).get("items", []),
    )
    rows: list[dict] = []
    for items in contexts:
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            rows.append(
                {
                    "item_id": item.get("url_hash") or item.get("title_hash"),
                    "run_id": run_id,
                    "normalized_symbol": normalized_symbol,
                    "provider": item.get("provider"),
                    "source_name": item.get("source_name"),
                    "domain": item.get("domain"),
                    "title": item.get("title"),
                    "snippet": item.get("snippet"),
                    "url": item.get("url"),
                    "url_hash": item.get("url_hash"),
                    "title_hash": item.get("title_hash"),
                    "published_at": item.get("published_at"),
                    "fetched_at": item.get("fetched_at"),
                    "language": item.get("language"),
                    "macro_or_micro": item.get("macro_or_micro"),
                    "event_class": item.get("event_class"),
                    "relevance_score": item.get("relevance_score"),
                    "freshness_score": item.get("freshness_score"),
                    "source_authority_score": item.get("source_authority_score"),
                    "confidence_score": item.get("confidence_score"),
                    "cluster_id": item.get("cluster_id"),
                }
            )
    return [row for row in rows if row.get("item_id") and row.get("title") and row.get("url")]


def _news_cluster_rows(payload: dict) -> list[dict]:
    run_id = payload.get("run_id")
    normalized_symbol = payload.get("normalized_symbol")
    clusters = payload.get("news_evidence", {}).get("clusters", [])
    rows: list[dict] = []
    if not isinstance(clusters, list):
        return rows
    for cluster in clusters:
        if not isinstance(cluster, dict):
            continue
        rows.append(
            {
                "cluster_id": cluster.get("cluster_id"),
                "run_id": run_id,
                "normalized_symbol": normalized_symbol,
                "representative_title": cluster.get("representative_title"),
                "macro_or_micro": cluster.get("macro_or_micro"),
                "event_class": cluster.get("event_class"),
                "source_count": cluster.get("source_count"),
                "item_count": cluster.get("item_count"),
                "dropped_count": cluster.get("dropped_count"),
                "max_relevance_score": cluster.get("max_relevance_score"),
            }
        )
    return [row for row in rows if row.get("cluster_id") and row.get("representative_title")]


def _news_evidence_link_rows(payload: dict) -> list[dict]:
    """The links between the articles and the groups that are stored for this analysis.

    An analysis stores fewer articles and groups than it links, and a link to a row that is not
    stored can never be read back (audit finding F8).
    """

    item_ids = {row["item_id"] for row in _news_item_rows(payload)}
    cluster_ids = {row["cluster_id"] for row in _news_cluster_rows(payload)}
    run_id = payload.get("run_id")
    links = payload.get("news_evidence", {}).get("links", [])
    rows: list[dict] = []
    if not isinstance(links, list):
        return rows
    for link in links:
        if not isinstance(link, dict):
            continue
        rows.append(
            {
                "run_id": run_id,
                "cluster_id": link.get("cluster_id"),
                "item_id": link.get("url_hash") or link.get("title_hash"),
                "evidence_type": "ADVISORY_NEWS_METADATA",
                "relevance_score": link.get("relevance_score"),
            }
        )
    return [
        row
        for row in rows
        if row.get("run_id") and row["cluster_id"] in cluster_ids and row["item_id"] in item_ids
    ]
