"""FastAPI application factory."""

from __future__ import annotations

import base64
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, Cookie, Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from crypto_probability_engine import lattice_pilot
from crypto_probability_engine.adapters.http_client import close_pool
from crypto_probability_engine.adapters.public_market import BinancePublicAdapter, OkxPublicAdapter
from crypto_probability_engine.adapters.symbol_universe import resolve_symbol_availability
from crypto_probability_engine.api import save_receipt
from crypto_probability_engine.api.analysis_service import (
    analyze_request,
    current_persistence_status,
    finish_waiting_saves,
    record_analysis_event,
    schedule_best_effort_persist,
)
from crypto_probability_engine.api.auth import (
    DEV_SESSION_COOKIE,
    SESSION_COOKIE,
    LoginRequest,
    authenticate_dev,
    authenticate_login,
    clear_session_cookies,
    session_prediction_origin,
    set_session_cookie,
    verify_session_token,
)
from crypto_probability_engine.api.automation_endpoint import register_automation_endpoint
from crypto_probability_engine.api.calibration_endpoint import (
    register_calibration_endpoint,
    schedule_skill_evidence_refresh,
)
from crypto_probability_engine.api.errors import api_error
from crypto_probability_engine.api.health import runtime_health, system_status
from crypto_probability_engine.api.request_events import (
    AUTOMATION_PREFIX,
    RequestEventMiddleware,
)
from crypto_probability_engine.api.request_guard import RequestGuardMiddleware
from crypto_probability_engine.api.schemas import (
    AnalysisRequest,
    BatchAnalysisRequest,
    BuildInfoResponse,
    ErrorCode,
    WatchlistRequest,
)
from crypto_probability_engine.config.build_info import build_info_payload
from crypto_probability_engine.config.settings import Settings, get_settings
from crypto_probability_engine.config.unit_discipline import utc_now
from crypto_probability_engine.detail.saved_run_view import attach_saved_run_view
from crypto_probability_engine.normalizers.symbols import SymbolNormalizationError, normalize_symbol
from crypto_probability_engine.persistence import reader_identity
from crypto_probability_engine.persistence.history_reads import (
    recent_runs_for_origin,
    run_ids_with_detail,
)
from crypto_probability_engine.persistence.prediction_origin import PredictionOrigin
from crypto_probability_engine.persistence.repository import (
    build_operator_repository,
    build_persistence_repository,
)
from crypto_probability_engine.persistence.run_store import InMemoryRunStore
from crypto_probability_engine.telemetry.events import EVENTS_SINK
from crypto_probability_engine.utils.sanitize import sanitize_for_export

WATCHLIST_LIMIT = 20
# Ten overviews of thirty analyses. recent_run_limit bounds only the runs this process holds.
RUN_LIST_LIMIT = 300
# An overview sends thirty analyses of about 57 KB to a phone; compressed, about a sixth.
COMPRESS_FROM_BYTES = 1024
# Never compressed: the liveness probe, every sign-in answer, and the F1 automation route, whose
# bytes and headers are governed.
PLAIN_PATHS = ("/healthcheck", "/v1/auth/", AUTOMATION_PREFIX)
FRONTEND_DIR = Path(__file__).resolve().parents[3] / "frontend"
# How many times the run store is listed for a route's visibility check before a listing that
# keeps raising is reported as the error it is (_listed_as_user_requested).
_RUN_LISTING_ATTEMPTS = 3


class SmallerAnswersMiddleware(GZipMiddleware):
    """Starlette's compression for every path that is not in PLAIN_PATHS."""

    async def __call__(self, scope, receive, send) -> None:
        if str(scope.get("path", "")).startswith(PLAIN_PATHS):
            await self.app(scope, receive, send)
            return
        await super().__call__(scope, receive, send)


def create_app(settings: Settings | None = None) -> FastAPI:
    # E2: the Space's direct Postgres uses UCPE_SPACE_DB_URL when it is set, else SUPABASE_DB_URL.
    app_settings, reader_source = reader_identity.evidence_reader_settings(
        settings or get_settings()
    )
    run_store = InMemoryRunStore(limit=app_settings.recent_run_limit)
    persistence_repository = build_persistence_repository(app_settings)
    try:
        skill_evidence_repository = build_operator_repository(app_settings)
    except Exception:
        skill_evidence_repository = None
    telemetry = EVENTS_SINK

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        # E2 (plan §8.3): one redacted, catalog-only report of the evidence reader's role per start.
        reader_identity.start_report(app_settings, reader_source)
        pilot = lattice_pilot.start(app_settings)
        try:
            yield
        finally:
            try:
                # First of all: the owner's analyses that still wait need the store open.
                await finish_waiting_saves(app.state.persistence_repository)
                if pilot is not None:
                    await pilot.stop()
                repositories = (persistence_repository, skill_evidence_repository)
                for repository in repositories:
                    close = getattr(repository, "close", None)
                    if callable(close):
                        close()
            finally:
                # The public providers' one connection pool (plan §9.1) lives as long as the app.
                close_pool()

    app = FastAPI(
        title=app_settings.app_name,
        version=app_settings.app_version,
        lifespan=lifespan,
    )
    app.state.run_store = run_store
    app.state.persistence_repository = persistence_repository
    app.state.skill_evidence_repository = skill_evidence_repository
    app.state.telemetry = telemetry

    # Innermost, so the refusals, the headers and the request event below stay what they were.
    # Level 6 is about half the work of the default 9 for less than 1% more bytes.
    app.add_middleware(
        SmallerAnswersMiddleware, minimum_size=COMPRESS_FROM_BYTES, compresslevel=6
    )
    origins = list(app_settings.strict_cors_origins) or ["http://localhost:7860", "http://127.0.0.1:7860"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )
    # Plan §13: cross-site writes and oversized bodies are refused before any route runs, and every
    # response gets the browser security headers. The CORS allowlist is the only cross-site write
    # policy. The F1 automation route passes through untouched.
    app.add_middleware(RequestGuardMiddleware, allowed_origins=origins)
    # Plan §10: one sanitized event per request; the F1 automation route passes through untouched.
    app.add_middleware(RequestEventMiddleware, sink=telemetry)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        if hasattr(exc, "status_code") and hasattr(exc, "detail"):
            raise exc
        return JSONResponse(
            status_code=500,
            content=api_error(
                500,
                ErrorCode.BACKEND_TIMEOUT,
                "Unexpected backend failure.",
            ).detail,
        )

    @app.get("/healthcheck")
    def healthcheck() -> dict:
        return runtime_health(app_settings)

    @app.get("/v1/build-info", response_model=BuildInfoResponse)
    def get_build_info() -> JSONResponse:
        payload = BuildInfoResponse.model_validate(build_info_payload()).model_dump(mode="json")
        return JSONResponse(
            content=payload,
            headers={
                "Cache-Control": "no-store",
                "Pragma": "no-cache",
            },
        )

    def require_app_session(
        session_token: str | None = Cookie(default=None, alias=SESSION_COOKIE),  # noqa: B008
    ) -> dict:
        return verify_session_token(session_token, app_settings)

    def require_app_dev_session(
        session_token: str | None = Cookie(default=None, alias=DEV_SESSION_COOKIE),  # noqa: B008
    ) -> dict:
        return verify_session_token(session_token, app_settings, require_dev=True)

    @app.get("/v1/system_status")
    def get_system_status(_session: dict = Depends(require_app_session)) -> dict:  # noqa: B008
        return system_status(
            app_settings,
            persistence=_persistence_diagnostic(app.state.persistence_repository),
        )

    @app.post("/v1/auth/login")
    def login(body: LoginRequest, request: Request, response: Response) -> dict:
        token = authenticate_login(request, body, app_settings)
        set_session_cookie(response, token, app_settings)
        return {"ok": True}

    @app.post("/v1/auth/logout")
    def logout(
        response: Response,
        _session: dict = Depends(require_app_session),  # noqa: B008
    ) -> dict:
        clear_session_cookies(response, app_settings)
        return {"ok": True}

    @app.post("/v1/auth/dev")
    def dev_login(body: LoginRequest, request: Request, response: Response) -> dict:
        token = authenticate_dev(request, body, app_settings)
        set_session_cookie(response, token, app_settings, dev=True)
        return {"ok": True}

    @app.get("/v1/auth/dev")
    def dev_status(_session: dict = Depends(require_app_dev_session)) -> dict:  # noqa: B008
        return {"ok": True}

    register_calibration_endpoint(
        app,
        require_app_session=require_app_session,
        settings=app_settings,
    )
    # F1: the machine-only automation route. It never reads a human session, and the human routes
    # never read its credential. Off unless UCPE_AUTOMATION_ENABLED is set (503 otherwise).
    register_automation_endpoint(app, settings=app_settings)

    @app.post("/v1/analyze")
    def analyze(
        body: AnalysisRequest,
        background_tasks: BackgroundTasks,
        session: dict = Depends(require_app_session),  # noqa: B008
    ) -> dict:
        repository = app.state.persistence_repository
        prediction_origin = session_prediction_origin(session)
        result = analyze_request(
            body,
            settings=app_settings,
            run_store=run_store,
            persistence_status=current_persistence_status(repository),
            prediction_origin=prediction_origin,
        )
        schedule_best_effort_persist(
            background_tasks,
            repository,
            result,
            prediction_origin=prediction_origin,
        )
        schedule_skill_evidence_refresh(
            background_tasks,
            app.state.skill_evidence_repository,
        )
        record_analysis_event(result, prediction_origin=prediction_origin)
        return result

    @app.post("/v1/analyze_batch")
    def analyze_batch(
        body: BatchAnalysisRequest,
        background_tasks: BackgroundTasks,
        session: dict = Depends(require_app_session),  # noqa: B008
    ) -> dict:
        results: list[dict] = []
        errors: list[dict] = []
        items: list[dict] = []
        repository = app.state.persistence_repository
        prediction_origin = session_prediction_origin(session)
        for index, item in enumerate(body.requests):
            try:
                result = analyze_request(
                    item,
                    settings=app_settings,
                    run_store=run_store,
                    persistence_status=current_persistence_status(repository),
                    prediction_origin=prediction_origin,
                )
                schedule_best_effort_persist(
                    background_tasks,
                    repository,
                    result,
                    prediction_origin=prediction_origin,
                )
                record_analysis_event(result, prediction_origin=prediction_origin)
                results.append(result)
                items.append(
                    {
                        "index": index,
                        "symbol": item.symbol,
                        "status": "OK",
                        "run_id": result["run_id"],
                    }
                )
            except Exception as exc:
                if hasattr(exc, "detail"):
                    detail = exc.detail
                else:
                    detail = api_error(
                        500,
                        ErrorCode.BACKEND_TIMEOUT,
                        "Batch item failed.",
                    ).detail
                errors.append({"index": index, "detail": detail, "symbol": item.symbol})
                items.append(
                    {
                        "index": index,
                        "symbol": item.symbol,
                        "status": "ERROR",
                        "detail": detail,
                    }
                )
        schedule_skill_evidence_refresh(
            background_tasks,
            app.state.skill_evidence_repository,
        )
        return {"results": results, "errors": errors, "items": items}

    @app.get("/v1/watchlist")
    def list_watchlist(session: dict = Depends(require_app_session)) -> dict:  # noqa: B008
        repository = app.state.persistence_repository
        operator_id = session.get("sub", "operator")
        return {
            "symbols": repository.list_watchlist(operator_id=operator_id),
            "persistence_status": repository.persistence_status(),
        }

    @app.post("/v1/watchlist")
    def add_watchlist(
        body: WatchlistRequest,
        session: dict = Depends(require_app_session),  # noqa: B008
    ) -> dict:
        repository = app.state.persistence_repository
        operator_id = session.get("sub", "operator")
        symbol = _normalize_watchlist_symbol(body.symbol, app_settings)
        symbols = repository.list_watchlist(operator_id=operator_id)
        if symbol not in symbols and len(symbols) >= WATCHLIST_LIMIT:
            raise api_error(400, ErrorCode.BATCH_LIMIT_EXCEEDED, "Watchlist limit is 20 symbols.")
        repository.add_watchlist(symbol, operator_id=operator_id)
        return {
            "symbols": repository.list_watchlist(operator_id=operator_id),
            "persistence_status": repository.persistence_status(),
        }

    @app.delete("/v1/watchlist/{symbol:path}")
    def remove_watchlist(
        symbol: str,
        session: dict = Depends(require_app_session),  # noqa: B008
    ) -> dict:
        repository = app.state.persistence_repository
        operator_id = session.get("sub", "operator")
        normalized = _normalize_watchlist_symbol(symbol, app_settings, validate_live_support=False)
        repository.remove_watchlist(normalized, operator_id=operator_id)
        return {
            "symbols": repository.list_watchlist(operator_id=operator_id),
            "persistence_status": repository.persistence_status(),
        }

    @app.get("/v1/analyze/detail/{run_id}")
    def analyze_detail(
        run_id: str,
        _session: dict = Depends(require_app_session),  # noqa: B008
    ) -> dict:
        payload = run_store.get(run_id)
        if payload and not _listed_as_user_requested(run_store, run_id):
            raise api_error(404, ErrorCode.RUN_NOT_FOUND, "Run not found.")
        if not payload:
            durable = app.state.persistence_repository.get_run_detail(
                run_id,
                prediction_origin=PredictionOrigin.USER_REQUESTED.value,
            )
            if not durable:
                raise api_error(404, ErrorCode.RUN_NOT_FOUND, "Run not found.")
            # The run's view, with its gate framing, is built now from the facts the run stores,
            # never stored (owner ruling AD2): an old run and a new one read the same.
            return attach_saved_run_view(durable)
        return attach_saved_run_view(payload["detail_view"])

    @app.get("/v1/analyze/receipt/{run_id}")
    def analyze_receipt(
        run_id: str,
        _session: dict = Depends(require_app_session),  # noqa: B008
    ) -> dict:
        # Whether THIS analysis was saved (api/save_receipt.py). It reads; it writes nothing.
        # The detail route's visibility rule comes first: a run of another origin is not found.
        payload = run_store.get(run_id)
        if payload and not _listed_as_user_requested(run_store, run_id):
            raise api_error(404, ErrorCode.RUN_NOT_FOUND, "Run not found.")
        state = save_receipt.SAVE_RECEIPTS.get(run_id)
        if state is None:
            # No record of the save in this process (a restart, an evicted record): only the
            # repository can answer, and only a durable one can say SAVED.
            repository = app.state.persistence_repository
            state = save_receipt.unrecorded_state(
                stateless=current_persistence_status(repository) == "STATELESS",
                held=bool(payload),
                stored=_returns_user_requested_detail(repository, run_id),
            )
        if state is None:
            raise api_error(404, ErrorCode.RUN_NOT_FOUND, "Run not found.")
        return save_receipt.receipt_payload(run_id, state, utc_now())

    @app.get("/v1/runs")
    def recent_runs(_session: dict = Depends(require_app_session)) -> dict:  # noqa: B008
        origin = PredictionOrigin.USER_REQUESTED.value
        repository = app.state.persistence_repository
        source = "durable"
        session_memory_ids: set[str] = set()
        try:
            rows = recent_runs_for_origin(
                repository,
                RUN_LIST_LIMIT,
                prediction_origin=origin,
            )
        except Exception:
            source = "in_process"
            rows = [
                row
                for row in run_store.list_runs()
                if row.get("prediction_origin") == origin
            ]
            session_memory_ids = {str(row.get("run_id")) for row in rows}

        if source == "durable":
            durable_ids = {str(row.get("run_id")) for row in rows}
            for row in run_store.list_runs():
                run_id = str(row.get("run_id"))
                held_payload = run_store.get(run_id) or {}
                reference_state = held_payload.get("reference_state") or {}
                if (
                    row.get("prediction_origin") == origin
                    and reference_state.get("status") == "SERVED"
                    and run_id not in durable_ids
                ):
                    rows.append(row)
                    durable_ids.add(run_id)
                    session_memory_ids.add(run_id)
            if session_memory_ids:
                # Re-order only when a held reference was merged; durable order is otherwise kept.
                rows.sort(key=lambda row: str(row.get("run_id") or ""))
                rows.sort(key=lambda row: str(row.get("as_of_utc") or ""), reverse=True)
                rows = rows[:RUN_LIST_LIMIT]

        # Only ids that the durable list has proven. A row from this process has its detail here.
        durable_only_ids = [
            run_id
            for row in rows
            if (run_id := str(row.get("run_id"))) not in session_memory_ids
            and run_store.get(run_id) is None
        ]
        try:
            durable_detail_ids = run_ids_with_detail(
                repository,
                durable_only_ids,
                prediction_origin=origin,
            )
        except Exception:
            durable_detail_ids = set()

        normalized = []
        for row in rows:
            run_id = str(row.get("run_id"))
            in_process_detail = run_store.get(run_id) is not None
            normalized.append(
                {
                    "run_id": row.get("run_id"),
                    "symbol": row.get("symbol"),
                    "normalized_symbol": row.get("normalized_symbol"),
                    "analysis_mode": row.get("analysis_mode"),
                    "as_of_utc": row.get("as_of_utc"),
                    "analysis_hash": row.get("analysis_hash"),
                    "prediction_origin": origin,
                    "detail_available": in_process_detail
                    or run_id in durable_detail_ids,
                    "history_retention": (
                        "SESSION_MEMORY" if run_id in session_memory_ids else "DURABLE"
                    ),
                    "primary_timeframe": row.get("primary_timeframe"),
                    "data_source": row.get("data_source"),
                    "is_live_data": row.get("is_live_data"),
                }
            )
        return {"source": source, "runs": normalized}

    @app.get("/v1/debug/runs")
    def debug_runs(_session: dict = Depends(require_app_dev_session)) -> dict:  # noqa: B008
        return {"runs": run_store.list_runs()}

    @app.get("/v1/debug/runs/{run_id}")
    def debug_run(
        run_id: str,
        _session: dict = Depends(require_app_dev_session),  # noqa: B008
    ) -> dict:
        payload = run_store.get(run_id)
        if not payload:
            raise api_error(404, ErrorCode.RUN_NOT_FOUND, "Run not found.")
        return sanitize_for_export(payload)

    @app.get("/v1/debug/export/{run_id}")
    def debug_export(
        run_id: str,
        _session: dict = Depends(require_app_dev_session),  # noqa: B008
    ) -> dict:
        payload = run_store.get(run_id)
        if not payload:
            raise api_error(404, ErrorCode.RUN_NOT_FOUND, "Run not found.")
        sanitized = sanitize_for_export(payload)
        return {
            "debug_pack_version": "sprint1",
            "run": sanitized,
            "detail_view": sanitized["detail_view"],
            "news_addon_pack": {
                "news_addon_state": sanitized["news_addon_state"],
                "news_evidence": sanitized["news_evidence"],
                "micro_news_context": sanitized["micro_news_context"],
                "macro_context": sanitized["macro_context"],
            },
        }

    @app.get("/", include_in_schema=False)
    @app.get("/index.html", include_in_schema=False)
    def frontend_index() -> FileResponse:
        return FileResponse(
            FRONTEND_DIR / "index.html",
            media_type="text/html",
            headers={
                "Cache-Control": "no-store",
                "Pragma": "no-cache",
            },
        )

    # An iPhone takes its home-screen picture only as a PNG, and the page's own letters are a font
    # (scripts/make_font.py). Hugging Face refuses a push that holds a binary file: both are kept
    # as text and decoded here.
    @app.get("/assets/icon-180.png", include_in_schema=False)
    def home_screen_icon() -> Response:
        return _asset_kept_as_text("icon-180.png", "image/png")

    @app.get("/assets/ucpe-arcade.woff", include_in_schema=False)
    def own_font() -> Response:
        return _asset_kept_as_text("ucpe-arcade.woff", "font/woff")

    if FRONTEND_DIR.exists():
        app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")

    return app


app = create_app()


def _asset_kept_as_text(name: str, media_type: str) -> Response:
    text = (FRONTEND_DIR / "assets" / f"{name}.b64").read_text("ascii")
    return Response(
        base64.b64decode(text),
        media_type=media_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )


def _normalize_watchlist_symbol(
    raw_symbol: str,
    settings: Settings,
    *,
    validate_live_support: bool = True,
) -> str:
    try:
        symbol = normalize_symbol(raw_symbol)
    except SymbolNormalizationError as exc:
        raise api_error(400, ErrorCode.INVALID_SYMBOL, "Invalid or unsupported symbol.") from exc
    if validate_live_support and settings.data_mode == "live":
        providers = [
            provider
            for provider in (
                BinancePublicAdapter(settings=settings),
                OkxPublicAdapter(settings=settings),
            )
            if provider.name in settings.provider_priority
        ]
        resolution = resolve_symbol_availability(
            symbol,
            providers,
            ttl_seconds=settings.symbol_universe_cache_ttl_seconds,
        )
        if resolution.availability == "UNSUPPORTED":
            raise api_error(400, ErrorCode.INVALID_SYMBOL, "Unsupported spot USDT symbol.")
        if settings.cross_provider_required and resolution.availability in {
            "BINANCE_ONLY",
            "OKX_ONLY",
        }:
            message = (
                "Cross-provider confirmation required but symbol is available on only one provider."
            )
            raise api_error(
                400,
                ErrorCode.PROVIDER_DEGRADED,
                message,
            )
    return symbol.display


def _listed_as_user_requested(run_store, run_id: str) -> bool:
    """Whether the run store lists the run under the USER_REQUESTED origin: the visibility rule of
    the detail route and of the receipt route.

    The store is listed while another request may be adding a run to it. The store takes a lock for
    that (persistence/run_store.py), so its listing no longer raises. The attempts stay as a second
    guard: a listing that raises RuntimeError is made again, three attempts in all, and the third
    failure is raised as it is.
    """

    attempt = 0
    while True:
        attempt += 1
        try:
            return any(
                row.get("run_id") == run_id
                and row.get("prediction_origin") == PredictionOrigin.USER_REQUESTED.value
                for row in run_store.list_runs()
            )
        except RuntimeError:
            if attempt >= _RUN_LISTING_ATTEMPTS:
                raise


def _returns_user_requested_detail(repository, run_id: str) -> bool:
    """Whether the repository returns the run's detail for the USER_REQUESTED origin, as the
    detail route asks it. An unreadable store returns nothing: it proves no save."""

    try:
        return bool(
            repository.get_run_detail(
                run_id,
                prediction_origin=PredictionOrigin.USER_REQUESTED.value,
            )
        )
    except Exception:
        return False


def _persistence_diagnostic(repository) -> dict:
    status = current_persistence_status(repository)
    repository_type = _safe_repository_field(repository, "repository_type", "IN_MEMORY")
    circuit_state = _safe_repository_field(repository, "circuit_state", "STATELESS")
    return {
        "persistence_status": status,
        "repository_type": repository_type,
        "circuit_state": circuit_state,
    }


def _safe_repository_field(repository, method_name: str, fallback: str) -> str:
    method = getattr(repository, method_name, None)
    if not callable(method):
        return fallback
    try:
        value = method()
    except Exception:
        return fallback
    return str(value)
