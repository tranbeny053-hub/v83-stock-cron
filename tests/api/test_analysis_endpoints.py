from __future__ import annotations

import json
import threading
import time
from collections import OrderedDict
from datetime import UTC, datetime

import httpx
import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient

from crypto_probability_engine.api import analysis_service
from crypto_probability_engine.api import app as app_module
from crypto_probability_engine.api.app import create_app
from crypto_probability_engine.api.auth import dev_limiter, hash_code, session_limiter
from crypto_probability_engine.api.schemas import validate_analysis_response
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.persistence.repository import SupabaseRestRepository
from crypto_probability_engine.persistence.run_store import InMemoryRunStore


def make_client(*, recent_run_limit: int = 100) -> TestClient:
    session_limiter.reset()
    dev_limiter.reset()
    settings = Settings(
        access_code_hash=hash_code("operator-test-code"),
        dev_mode_code_hash=hash_code("dev-test-code"),
        session_signing_key="test-signing-key",
        dev_mode_enabled=True,
        session_cookie_secure=False,
        data_mode="fixture",
        recent_run_limit=recent_run_limit,
    )
    return TestClient(create_app(settings))


def login(client: TestClient) -> None:
    response = client.post("/v1/auth/login", json={"code": "operator-test-code"})
    assert response.status_code == 200


def dev_login(client: TestClient) -> None:
    response = client.post("/v1/auth/dev", json={"code": "dev-test-code"})
    assert response.status_code == 200


def test_analyze_metrics_only_returns_schema_valid_payload() -> None:
    client = make_client()
    login(client)
    response = client.post("/v1/analyze", json={"symbol": "BTC", "analysis_mode": "METRICS_ONLY"})
    assert response.status_code == 200
    payload = response.json()
    validate_analysis_response(payload)
    assert payload["news_addon_state"]["status"] == "DISABLED_METRICS_ONLY"
    assert payload["frontend_display"]["heat_legend"] == "Signal heat — not risk"
    assert payload["data_quality"]["is_live_data"] is False
    assert payload["data_quality"]["data_source"] == "FIXTURE_DEMO"
    assert payload["frontend_display"]["data_source"] == "FIXTURE_DEMO"
    assert payload["debug"]["persistence_status"] == "STATELESS"
    synthesis = payload["decision_synthesis"]
    assert synthesis["action_permission"]["can_enter_now"] is False
    assert synthesis["action_permission"]["can_chase"] is False
    assert synthesis["trade_plan_skeleton"]["disabled_reason"]
    assert payload["score_stack"]["news_influence_frac"] == 0.0
    assert payload["calibration_state"]["profitability_claim"] is False


def test_decision_brief_is_schema_valid_and_honesty_bounded() -> None:
    client = make_client()
    login(client)
    response = client.post(
        "/v1/analyze",
        json={"symbol": "BTC", "analysis_mode": "METRICS_ONLY", "timeframe": "4H"},
    )

    assert response.status_code == 200
    payload = response.json()
    validate_analysis_response(payload)
    brief = payload["decision_brief"]
    assert brief["action"] in {"NO_TRADE", "WATCHLIST", "SPOT_WATCH"}
    assert brief["probability_type"] == "UNCALIBRATED_HEURISTIC_6BAR_OUTCOME"
    assert brief["model_readiness"] == "HEURISTIC_UNCALIBRATED"
    assert brief["reliability_status"] == "INSUFFICIENT_SAMPLE"
    assert brief["profitability_claim"] is False
    assert brief["horizon_bars"] == 6
    assert brief["timeframe_label"] == "4H setup"
    assert brief["horizon_label"] == "~24H horizon"
    forbidden = {
        "LONG" + "_SETUP",
        "SHORT" + "_SETUP",
        "REAL" + "_LONG" + "_SIGNAL",
        "REAL" + "_SHORT" + "_SIGNAL",
        "BUY",
        "SELL",
        "SHORT",
    }
    serialized = json.dumps(brief)
    assert not any(item in serialized for item in forbidden)
    assert payload["detail_view"]["decision_brief"]["action"] == brief["action"]
    assert payload["timeframes"]["horizon_approx_label"] == "4H setup / ~24H horizon"
    assert payload["frontend_display"]["model_readiness_label"].startswith("Model readiness")


def test_persistence_failure_does_not_break_analysis() -> None:
    class BrokenRepository:
        def persistence_status(self) -> str:
            return "UNAVAILABLE"

        def save_run(self, summary: dict) -> str:
            raise RuntimeError("simulated persistence outage")

        def save_timeframe_result(self, row: dict) -> str:
            return "OK"

        def save_provider_observation(self, row: dict) -> str:
            return "OK"

    client = make_client()
    client.app.state.persistence_repository = BrokenRepository()
    login(client)
    started = time.perf_counter()
    response = client.post("/v1/analyze", json={"symbol": "BTC", "analysis_mode": "METRICS_ONLY"})
    elapsed = time.perf_counter() - started
    assert response.status_code == 200
    payload = response.json()
    validate_analysis_response(payload)
    assert payload["debug"]["persistence_status"] == "UNAVAILABLE"
    assert "simulated persistence outage" not in response.text
    assert elapsed < 0.5


def test_supabase_rest_unavailable_does_not_break_analysis() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"message": "database unavailable"})

    repo = SupabaseRestRepository(
        "https://project.example.supabase.co",
        "test-service-role-key",
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    assert repo.save_run({"run_id": "probe"}) == "UNAVAILABLE"

    client = make_client()
    client.app.state.persistence_repository = repo
    login(client)
    response = client.post("/v1/analyze", json={"symbol": "BTC", "analysis_mode": "METRICS_ONLY"})

    assert response.status_code == 200
    payload = response.json()
    validate_analysis_response(payload)
    assert payload["debug"]["persistence_status"] == "UNAVAILABLE"
    assert "test-service-role-key" not in response.text
    assert "project.example" not in response.text


def test_slow_persistence_is_scheduled_without_blocking_response() -> None:
    class SlowRepository:
        def persistence_status(self) -> str:
            return "OK"

        def save_run(self, summary: dict) -> str:
            time.sleep(0.75)
            return "UNAVAILABLE"

        def save_timeframe_result(self, row: dict) -> str:
            return "UNAVAILABLE"

        def save_provider_observation(self, row: dict) -> str:
            return "UNAVAILABLE"

    client = make_client()
    client.app.state.persistence_repository = SlowRepository()
    login(client)
    started = time.perf_counter()
    response = client.post("/v1/analyze", json={"symbol": "BTC", "analysis_mode": "METRICS_ONLY"})
    elapsed = time.perf_counter() - started
    assert response.status_code == 200
    validate_analysis_response(response.json())
    assert elapsed < 0.5


def test_persistence_executor_has_bounded_nonblocking_admission(monkeypatch) -> None:
    class CapturingExecutor:
        def __init__(self) -> None:
            self.jobs: list[tuple[object, tuple, dict]] = []
            self.raise_on_submit = False

        def submit(self, callable_, *args, **kwargs) -> None:
            if self.raise_on_submit:
                raise RuntimeError("simulated submit failure")
            self.jobs.append((callable_, args, kwargs))

    class RepositorySpy:
        def __init__(self) -> None:
            self.unavailable_marks = 0

        def mark_unavailable(self) -> None:
            self.unavailable_marks += 1

    capacity = analysis_service._MAX_IN_FLIGHT_PERSISTENCE_JOBS  # noqa: SLF001
    admission = threading.BoundedSemaphore(capacity)
    executor = CapturingExecutor()
    repository = RepositorySpy()
    work = analysis_service.PersistenceWork({}, {}, ())
    monkeypatch.setattr(analysis_service, "_PERSISTENCE_ADMISSION", admission)
    monkeypatch.setattr(analysis_service, "_PERSISTENCE_EXECUTOR", executor)
    monkeypatch.setattr(analysis_service, "_best_effort_persist", lambda *_args: "OK")

    for _ in range(capacity):
        analysis_service._submit_persistence_work(repository, work)  # noqa: SLF001

    started = time.perf_counter()
    analysis_service._submit_persistence_work(repository, work)  # noqa: SLF001
    elapsed = time.perf_counter() - started
    assert len(executor.jobs) == capacity
    assert elapsed < 0.1
    assert repository.unavailable_marks == 0, "a full queue says nothing about the store"

    callable_, args, kwargs = executor.jobs[0]
    assert callable_(*args, **kwargs) == "OK"
    analysis_service._submit_persistence_work(repository, work)  # noqa: SLF001
    assert len(executor.jobs) == capacity + 1

    def raise_during_persistence(*_args) -> str:
        raise RuntimeError("simulated persistence failure")

    monkeypatch.setattr(analysis_service, "_best_effort_persist", raise_during_persistence)
    callable_, args, kwargs = executor.jobs[1]
    with pytest.raises(RuntimeError, match="simulated persistence failure"):
        callable_(*args, **kwargs)
    analysis_service._submit_persistence_work(repository, work)  # noqa: SLF001
    assert len(executor.jobs) == capacity + 2

    monkeypatch.setattr(analysis_service, "_best_effort_persist", lambda *_args: "OK")
    callable_, args, kwargs = executor.jobs[2]
    assert callable_(*args, **kwargs) == "OK"
    executor.raise_on_submit = True
    analysis_service._submit_persistence_work(repository, work)  # noqa: SLF001
    assert repository.unavailable_marks == 0, "neither does an executor that takes no job"
    executor.raise_on_submit = False
    analysis_service._submit_persistence_work(repository, work)  # noqa: SLF001
    assert len(executor.jobs) == capacity + 3


def test_persist_analysis_now_unaffected_by_persistence_admission_bound(
    monkeypatch,
) -> None:
    class RepositorySpy:
        def __init__(self) -> None:
            self.persisted_run_ids: list[str] = []

        def persistence_status(self) -> str:
            return "OK"

        def save_run(self, summary) -> str:
            self.persisted_run_ids.append(str(summary.get("run_id")))
            return "OK"

        def save_timeframe_result(self, _row) -> str:
            return "OK"

        def save_provider_observation(self, _row) -> str:
            return "OK"

        def save_prediction(self, _row) -> str:
            return "OK"

        def save_feature_snapshot(self, _row) -> str:
            return "INSERTED"

    capacity = analysis_service._MAX_IN_FLIGHT_PERSISTENCE_JOBS  # noqa: SLF001
    exhausted_admission = threading.BoundedSemaphore(capacity)
    for _ in range(capacity):
        assert exhausted_admission.acquire(blocking=False)
    monkeypatch.setattr(
        analysis_service,
        "_PERSISTENCE_ADMISSION",
        exhausted_admission,
    )
    repository = RepositorySpy()
    run_id = "sync-persistence-admission-test"
    prediction_id = f"{run_id}:4H"
    payload = {"run_id": run_id}
    analysis_service._remember_prediction_persistence(  # noqa: SLF001
        run_id,
        {"prediction_id": prediction_id},
        {"prediction_id": prediction_id},
        None,
        derivatives_snapshot_required=False,
    )

    try:
        result = analysis_service.persist_analysis_now(payload, repository)
    finally:
        analysis_service._pop_prediction_persistence(payload)  # noqa: SLF001

    assert result["overall"] == "OK"
    assert repository.persisted_run_ids == [run_id]


def test_analyze_monthly_timeframe_returns_schema_valid_payload() -> None:
    client = make_client()
    login(client)
    response = client.post(
        "/v1/analyze",
        json={"symbol": "BTC", "analysis_mode": "METRICS_ONLY", "timeframe": "1M"},
    )
    assert response.status_code == 200
    payload = response.json()
    validate_analysis_response(payload)
    assert payload["timeframes"]["primary"] == "1M"
    horizon = payload["probability_state"]["horizons"]["H_primary"]
    assert horizon["p_up_frac"] + horizon["p_down_frac"] + horizon["p_timeout_frac"] == 1.0
    assert payload["epistemic_sufficiency_state"]["min_history_bars"] == 24
    assert payload["epistemic_sufficiency_state"]["sufficiency_level"] in {
        "LOW_SAMPLE",
        "SUFFICIENT",
    }


def test_news_addon_unavailable_and_metrics_unaffected() -> None:
    client = make_client()
    login(client)
    metrics = client.post("/v1/analyze", json={"symbol": "BTC", "analysis_mode": "METRICS_ONLY"})
    addon = client.post("/v1/analyze", json={"symbol": "BTC", "analysis_mode": "NEWS_ADDON"})
    assert metrics.status_code == 200
    assert addon.status_code == 200
    metrics_payload = metrics.json()
    addon_payload = addon.json()
    assert addon_payload["news_addon_state"]["status"] == "UNAVAILABLE"
    assert metrics_payload["probability_state"] == addon_payload["probability_state"]
    assert metrics_payload["score_stack"] == addon_payload["score_stack"]


def test_advisory_news_fixture_does_not_change_score_or_disposition(monkeypatch) -> None:
    from crypto_probability_engine.news.contract import build_news_blocks as real_build_news_blocks
    from crypto_probability_engine.news.models import make_news_item

    item = make_news_item(
        provider="gdelt",
        source_name="Reuters",
        domain="reuters.com",
        title="Bitcoin ETF flows rise as macro liquidity improves",
        snippet="Metadata-only advisory news fixture.",
        url="https://example.com/btc-advisory",
        published_at="2026-06-08T10:00:00Z",
        fetched_at=datetime(2026, 6, 8, 12, 0, tzinfo=UTC),
    )

    class FixtureSource:
        name = "fixture_news"

        def is_configured(self) -> bool:
            return True

        def fetch_items(self, symbol: str):
            return (item,)

        def fetch_macro_observations(self):
            return ()

    def fixture_news_blocks(*, analysis_mode, symbol, sources=None, settings=None):
        if analysis_mode.value == "NEWS_ADDON":
            return real_build_news_blocks(
                analysis_mode=analysis_mode,
                symbol=symbol,
                sources=[FixtureSource()],
            )
        return real_build_news_blocks(
            analysis_mode=analysis_mode,
            symbol=symbol,
            sources=sources,
            settings=settings,
        )

    monkeypatch.setattr(
        "crypto_probability_engine.api.analysis_service.build_news_blocks",
        fixture_news_blocks,
    )
    client = make_client()
    login(client)

    metrics = client.post("/v1/analyze", json={"symbol": "BTC", "analysis_mode": "METRICS_ONLY"})
    addon = client.post("/v1/analyze", json={"symbol": "BTC", "analysis_mode": "NEWS_ADDON"})

    assert metrics.status_code == 200
    assert addon.status_code == 200
    metrics_payload = metrics.json()
    addon_payload = addon.json()
    assert addon_payload["news_addon_state"]["status"] in {"OK", "DEGRADED"}
    assert addon_payload["news_addon_state"]["influence_mode"] == "ADVISORY_DISPLAY_ONLY"
    assert addon_payload["news_addon_state"]["news_influence_frac"] == 0.0
    assert metrics_payload["probability_state"] == addon_payload["probability_state"]
    assert metrics_payload["score_stack"] == addon_payload["score_stack"]
    assert metrics_payload["gate_result"] == addon_payload["gate_result"]


def test_news_provider_degradation_keeps_analysis_200(monkeypatch) -> None:
    from crypto_probability_engine.news.adapters.common import NewsProviderError
    from crypto_probability_engine.news.models import MacroObservation

    class FredOkSource:
        name = "fred"

        def is_configured(self) -> bool:
            return True

        def fetch_items(self, symbol: str):
            return ()

        def fetch_macro_observations(self):
            return (
                MacroObservation(
                    provider="fred",
                    series_id="FEDFUNDS",
                    label="Effective Federal Funds Rate",
                    observation_date="2026-06-01",
                    value=4.25,
                    fetched_at="2026-06-08T12:00:00Z",
                ),
            )

    class BrokenGdeltSource:
        name = "gdelt"
        last_diagnostics = {
            "provider": "gdelt",
            "configured": True,
            "healthy": False,
            "status": "UNAVAILABLE",
            "item_count": 0,
            "macro_observation_count": 0,
            "last_failure_http_status": 429,
            "last_failure_error_code": "RATE_LIMITED",
            "last_failure_error_type": "RATE_LIMIT",
            "last_failure_operation": "GET /api/v2/doc/doc",
            "retry_after_seconds": 60,
            "cache_status": "MISS_RATE_LIMIT",
            "warnings": ["gdelt: rate limited"],
        }

        def is_configured(self) -> bool:
            return True

        def fetch_items(self, symbol: str):
            raise NewsProviderError(
                "RATE_LIMITED",
                "gdelt: rate limited",
                provider="gdelt",
                http_status=429,
                error_code="RATE_LIMITED",
                error_type="RATE_LIMIT",
            )

        def fetch_macro_observations(self):
            return ()

    class BrokenNewsApiSource:
        name = "newsapi"
        last_diagnostics = {
            "provider": "newsapi",
            "configured": True,
            "healthy": False,
            "status": "UNAVAILABLE",
            "item_count": 0,
            "macro_observation_count": 0,
            "last_failure_http_status": 401,
            "last_failure_error_code": "apiKeyInvalid",
            "last_failure_error_type": "AUTH",
            "last_failure_operation": "GET /v2/everything",
            "cache_status": "BYPASS",
            "warnings": ["newsapi: api key invalid or inactive"],
        }

        def is_configured(self) -> bool:
            return True

        def fetch_items(self, symbol: str):
            raise NewsProviderError(
                "PROVIDER_DEGRADED",
                "newsapi: api key invalid or inactive",
                provider="newsapi",
                http_status=401,
                error_code="apiKeyInvalid",
                error_type="AUTH",
            )

        def fetch_macro_observations(self):
            return ()

    monkeypatch.setattr(
        "crypto_probability_engine.news.contract.build_live_news_sources",
        lambda settings: [FredOkSource(), BrokenGdeltSource(), BrokenNewsApiSource()],
    )
    client = make_client()
    login(client)

    response = client.post("/v1/analyze", json={"symbol": "BTC", "analysis_mode": "NEWS_ADDON"})

    assert response.status_code == 200
    payload = response.json()
    validate_analysis_response(payload)
    assert payload["news_addon_state"]["status"] == "DEGRADED"
    assert payload["news_addon_state"]["news_influence_frac"] == 0.0
    statuses = {
        status["provider"]: status for status in payload["news_addon_state"]["provider_status"]
    }
    assert statuses["fred"]["status"] == "OK"
    assert statuses["gdelt"]["last_failure_http_status"] == 429
    assert statuses["newsapi"]["last_failure_error_code"] == "apiKeyInvalid"
    assert "api key invalid" in response.text
    assert "NEWSAPI_KEY" not in response.text


def test_batch_partial_failure_preserves_identity_and_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    analyze_calls = 0
    original_analyze_request = app_module.analyze_request

    def counted_analyze_request(*args, **kwargs):
        nonlocal analyze_calls
        analyze_calls += 1
        return original_analyze_request(*args, **kwargs)

    monkeypatch.setattr(app_module, "analyze_request", counted_analyze_request)
    client = make_client()
    login(client)
    response = client.post(
        "/v1/analyze_batch",
        json={
            "requests": [
                {"symbol": "BTC", "analysis_mode": "METRICS_ONLY"},
                {"symbol": "$NOPE", "analysis_mode": "METRICS_ONLY"},
                {"symbol": "eth/usdt", "analysis_mode": "METRICS_ONLY"},
            ]
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert analyze_calls == 3
    assert [result["symbol"] for result in payload["results"]] == ["BTC", "eth/usdt"]
    assert len(payload["errors"]) == 1
    error = payload["errors"][0]
    assert error["index"] == 1
    assert error["symbol"] == "$NOPE"
    assert error["detail"]["error"]["code"] == "INVALID_SYMBOL"

    items = payload["items"]
    assert [item["symbol"] for item in items] == ["BTC", "$NOPE", "eth/usdt"]
    assert [item["status"] for item in items] == ["OK", "ERROR", "OK"]
    assert [item["index"] for item in items] == [0, 1, 2]
    assert items[0]["run_id"] == payload["results"][0]["run_id"]
    assert items[2]["run_id"] == payload["results"][1]["run_id"]
    assert "detail" not in items[0]
    assert "detail" not in items[2]
    assert items[1]["detail"] == error["detail"]
    assert "run_id" not in items[1]


def test_detail_lookup_returns_detail_view() -> None:
    client = make_client()
    login(client)
    analyze = client.post("/v1/analyze", json={"symbol": "BTC"})
    run_id = analyze.json()["run_id"]
    detail = client.get(f"/v1/analyze/detail/{run_id}")
    assert detail.status_code == 200
    assert detail.json()["run_id"] == run_id
    # Owner ruling AD2: a reopened run's view, with its gate framing, is built when it is read,
    # from the facts it stores, and its gate authority equals the live analysis's own.
    read = detail.json()["saved_run_view"]
    assert read["schema_version"] == "saved_run_view.v1"
    # The same gate view, except the evidence gate's entry: the live analysis gives the reason
    # for its verdict, and the reopened run says the verdict is not kept (it is not stored).
    live = analyze.json()["decision_view"]["gates"]
    assert {**read["gates"], "blocks": None} == {**live, "blocks": None}
    for mine, theirs in zip(read["gates"]["blocks"], live["blocks"], strict=True):
        assert {**mine, "detail": None} == {**theirs, "detail": None}
        if mine["kind"] == "EVIDENCE":
            assert mine["detail"].endswith("Its verdict and counts are not kept in saved history.")
            assert "resolved outcomes" in theirs["detail"]
        else:
            assert mine["detail"] == theirs["detail"]
    assert read["gates"]["schema_version"] == "gate_view.v1"
    assert "saved_run_view" not in analyze.json()["detail_view"], "the view is never stored"
    assert "gate_view" not in detail.json()


def test_a_durable_detail_gets_its_gate_framing_when_it_is_read() -> None:
    stored_gate = {
        "action": "NO_TRADE",
        "hard_gate_passed": False,
        "hard_blocks": ["TAIL_RISK_BREACH", "SKILL_NOT_DEMONSTRATED"],
        "risk_guard_applied": True,
    }
    stored = {"run_id": "durable-run", "invalidation_detail": stored_gate}

    class DurableDetailRepository:
        def get_run_detail(self, run_id: str, *, prediction_origin: str) -> dict | None:
            return dict(stored) if run_id == "durable-run" else None

    client = make_client()
    client.app.state.persistence_repository = DurableDetailRepository()
    login(client)

    restored = client.get("/v1/analyze/detail/durable-run").json()

    assert restored["invalidation_detail"] == stored_gate
    gates = restored["saved_run_view"]["gates"]
    assert gates["risk_gate_active"] is True
    assert gates["summary"] == (
        "A risk gate is active: Extreme-move risk is too high. The evidence gate is active too: "
        "directional skill is not established for this model and timeframe."
    )
    assert gates["framing"].startswith("The risk gate (Extreme-move risk is too high) is a finding")
    assert restored["saved_run_view"]["disposition"] == "NO_TRADE"
    assert "saved_run_view" not in stored


@pytest.mark.parametrize(
    ("prediction_origin", "expects_detail"),
    [
        ("USER_REQUESTED", True),
        ("CONTROLLED_SMOKE", False),
        ("SCHEDULED_SHADOW_EVIDENCE", False),
    ],
)
def test_the_detail_joins_the_persistence_work_only_for_user_requested(
    prediction_origin: str,
    expects_detail: bool,
) -> None:
    """Plan §8.1: the required detail payload is part of the core bundle. It is written inside the
    confirmed persistence (and its receipt), never as a separate task, and stays sanitized."""

    class DetailRepository:
        def persistence_status(self) -> str:
            return "OK"

        def save_run_detail(self, _row: dict) -> str:
            return "OK"

    payload = {
        "run_id": "run-detail",
        "analysis_hash": "analysis-hash",
        "detail_view": {
            "run_id": "run-detail",
            "article_body": "full article body",
            "api_secret_key": "highly-sensitive",
        },
    }
    background_tasks = BackgroundTasks()

    analysis_service.schedule_best_effort_persist(
        background_tasks,
        DetailRepository(),
        payload,
        prediction_origin=prediction_origin,
    )

    names = [task.func.__name__ for task in background_tasks.tasks]
    assert names == ["_submit_persistence_work"]
    stored = background_tasks.tasks[0].args[1].run_detail_row
    assert (stored is not None) == expects_detail
    if stored is not None:
        assert stored["run_id"] == "run-detail"
        assert stored["analysis_hash"] == "analysis-hash"
        assert stored["detail_payload"]["article_body"] == "[removed]"
        assert stored["detail_payload"]["api_secret_key"] == "set (****)"
        assert "full article body" not in json.dumps(stored)
        assert "highly-sensitive" not in json.dumps(stored)


def test_no_detail_without_a_repository_that_stores_details() -> None:
    class NoDetailRepository:
        def persistence_status(self) -> str:
            return "OK"

    background_tasks = BackgroundTasks()
    analysis_service.schedule_best_effort_persist(
        background_tasks,
        NoDetailRepository(),
        {"run_id": "run-x", "detail_view": {"run_id": "run-x"}},
        prediction_origin="USER_REQUESTED",
    )
    assert background_tasks.tasks[0].args[1].run_detail_row is None


def test_schedule_best_effort_persist_requires_prediction_origin() -> None:
    with pytest.raises(TypeError):
        analysis_service.schedule_best_effort_persist(  # type: ignore[call-arg]
            BackgroundTasks(),
            None,
            {},
        )


def test_detail_lookup_uses_durable_user_requested_detail_after_restart() -> None:
    class DurableDetailRepository:
        def get_run_detail(self, run_id: str, *, prediction_origin: str) -> dict | None:
            assert prediction_origin == "USER_REQUESTED"
            if run_id == "durable-run":
                return {"run_id": run_id, "sections": {"score": "restored"}}
            return None

    client = make_client()
    client.app.state.persistence_repository = DurableDetailRepository()
    login(client)

    restored = client.get("/v1/analyze/detail/durable-run")
    missing = client.get("/v1/analyze/detail/missing-run")

    assert restored.status_code == 200
    # The stored detail, whole, and the view built from it when it was read: this one stores no
    # gate result, and the view says so.
    answer = restored.json()
    read = answer.pop("saved_run_view")
    assert answer == {
        "run_id": "durable-run",
        "sections": {"score": "restored"},
    }
    assert read["schema_version"] == "saved_run_view.v1"
    assert read["gates"] is None and read["gates_note"].startswith("No gate result can be read")
    assert missing.status_code == 404


def test_recent_runs_requires_normal_session_and_filters_non_user_origins() -> None:
    client = make_client()
    assert client.get("/v1/runs").status_code == 401
    login(client)
    analyzed = client.post("/v1/analyze", json={"symbol": "BTC"}).json()
    store = client.app.state.run_store
    smoke = {**analyzed, "run_id": "smoke-run", "analysis_hash": "smoke-hash"}
    scheduled = {**analyzed, "run_id": "scheduled-run", "analysis_hash": "scheduled-hash"}
    store.put("smoke-run", smoke, prediction_origin="CONTROLLED_SMOKE")
    store.put(
        "scheduled-run",
        scheduled,
        prediction_origin="SCHEDULED_SHADOW_EVIDENCE",
    )

    response = client.get("/v1/runs")

    assert response.status_code == 200
    assert response.json()["source"] == "in_process"
    assert [row["run_id"] for row in response.json()["runs"]] == [analyzed["run_id"]]
    assert response.json()["runs"][0]["prediction_origin"] == "USER_REQUESTED"
    assert response.json()["runs"][0]["detail_available"] is True
    assert response.json()["runs"][0]["normalized_symbol"] == analyzed["normalized_symbol"]

    smoke_detail = client.get("/v1/analyze/detail/smoke-run")
    assert smoke_detail.status_code == 404


def test_recent_runs_excludes_constructor_run_without_recorded_origin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_client = make_client()
    login(source_client)
    analyzed = source_client.post("/v1/analyze", json={"symbol": "BTC"}).json()
    legacy = {**analyzed, "run_id": "legacy-run", "analysis_hash": "legacy-hash"}
    store = InMemoryRunStore(runs=OrderedDict([("legacy-run", legacy)]))
    monkeypatch.setattr(
        "crypto_probability_engine.api.app.InMemoryRunStore",
        lambda *, limit: store,
    )
    client = make_client()
    login(client)

    assert store.list_runs()[0]["prediction_origin"] == "UNCLASSIFIED"
    assert client.get("/v1/runs").json() == {"source": "in_process", "runs": []}


def test_scheduled_collector_run_remains_verbatim_and_detail_retrievable() -> None:
    client = make_client()
    login(client)
    analyzed = client.post("/v1/analyze", json={"symbol": "BTC"}).json()
    store = client.app.state.run_store
    store.runs.clear()
    scheduled = {**analyzed, "run_id": "scheduled-run"}
    expected = scheduled.copy()
    store.put(
        "scheduled-run",
        scheduled,
        prediction_origin="SCHEDULED_SHADOW_EVIDENCE",
    )

    assert store.get("scheduled-run") is scheduled
    assert scheduled == expected
    assert client.get("/v1/runs").json() == {"source": "in_process", "runs": []}
    detail = client.get("/v1/analyze/detail/scheduled-run")
    assert detail.status_code == 404


def test_recent_runs_prefers_durable_rows_and_marks_missing_detail() -> None:
    client = make_client()
    login(client)

    class DurableRepository:
        def recent_runs_for_origin(self, limit: int, *, prediction_origin: str) -> list[dict]:
            assert limit == 300
            assert prediction_origin == "USER_REQUESTED"
            return [
                {
                    "run_id": "restored-run",
                    "symbol": "ETH",
                    "normalized_symbol": "ETH/USDT",
                    "analysis_mode": "METRICS_ONLY",
                    "as_of_utc": "2026-08-27T00:00:00Z",
                    "analysis_hash": "restored-hash",
                    "primary_timeframe": "1D",
                    "data_source": "durable_feed",
                    "is_live_data": False,
                }
            ]

        def persistence_status(self) -> str:
            return "OK"

        def run_ids_with_detail(
            self, run_ids: list[str], *, prediction_origin: str
        ) -> set[str]:
            assert run_ids == ["restored-run"]
            assert prediction_origin == "USER_REQUESTED"
            return set()

    client.app.state.persistence_repository = DurableRepository()

    payload = client.get("/v1/runs").json()

    assert payload == {
        "source": "durable",
        "runs": [
            {
                "run_id": "restored-run",
                "symbol": "ETH",
                "normalized_symbol": "ETH/USDT",
                "analysis_mode": "METRICS_ONLY",
                "as_of_utc": "2026-08-27T00:00:00Z",
                "analysis_hash": "restored-hash",
                "prediction_origin": "USER_REQUESTED",
                "detail_available": False,
                "primary_timeframe": "1D",
                "data_source": "durable_feed",
                "is_live_data": False,
                "history_retention": "DURABLE",
            }
        ],
    }


def test_recent_runs_merges_only_held_served_references_and_respects_order_and_limit(
    monkeypatch,
) -> None:
    monkeypatch.setattr(app_module, "RUN_LIST_LIMIT", 4)
    client = make_client()
    login(client)
    store = client.app.state.run_store
    store.limit = 10
    base = {
        "symbol": "BTC",
        "normalized_symbol": "BTC/USDT",
        "analysis_mode": "METRICS_ONLY",
        "analysis_hash": "memory-hash",
        "timeframes": {"primary": "4H"},
        "data_quality": {"data_source": "fixture", "is_live_data": False},
    }

    def held(run_id: str, as_of: str, *, served: bool, origin: str = "USER_REQUESTED") -> None:
        payload = {**base, "run_id": run_id, "as_of_utc": as_of}
        if served:
            payload["reference_state"] = {"status": "SERVED"}
        store.put(run_id, payload, prediction_origin=origin)

    held("memory-new", "2026-08-24T00:00:00Z", served=True)
    held("memory-middle", "2026-08-21T00:00:00Z", served=True)
    held("durable-dup", "2026-08-22T00:00:00Z", served=True)
    held("heuristic-held", "2026-08-23T00:00:00Z", served=False)
    held("smoke-reference", "2026-08-26T00:00:00Z", served=True, origin="CONTROLLED_SMOKE")
    held(
        "scheduled-reference",
        "2026-08-27T00:00:00Z",
        served=True,
        origin="SCHEDULED_SHADOW_EVIDENCE",
    )

    def durable_row(run_id: str, as_of: str) -> dict:
        return {
            "run_id": run_id,
            "symbol": "ETH",
            "normalized_symbol": "ETH/USDT",
            "analysis_mode": "METRICS_ONLY",
            "as_of_utc": as_of,
            "analysis_hash": f"{run_id}-hash",
            "primary_timeframe": "1D",
            "data_source": "durable",
            "is_live_data": False,
        }

    class DurableRepository:
        def recent_runs_for_origin(self, limit: int, *, prediction_origin: str) -> list[dict]:
            assert limit == 4 and prediction_origin == "USER_REQUESTED"
            return [
                durable_row("durable-old", "2026-08-20T00:00:00Z"),
                durable_row("durable-dup", "2026-08-22T00:00:00Z"),
                durable_row("heuristic-held", "2026-08-23T00:00:00Z"),
            ]

        def persistence_status(self) -> str:
            return "OK"

        def run_ids_with_detail(self, run_ids: list[str], *, prediction_origin: str) -> set[str]:
            return set(run_ids)

    client.app.state.persistence_repository = DurableRepository()
    response = client.get("/v1/runs").json()

    assert response["source"] == "durable"
    assert [row["run_id"] for row in response["runs"]] == [
        "memory-new",
        "heuristic-held",
        "durable-dup",
        "memory-middle",
    ]
    assert len({row["run_id"] for row in response["runs"]}) == 4
    retention = {row["run_id"]: row["history_retention"] for row in response["runs"]}
    assert retention == {
        "memory-new": "SESSION_MEMORY",
        "heuristic-held": "DURABLE",
        "durable-dup": "DURABLE",
        "memory-middle": "SESSION_MEMORY",
    }
    assert all(row["detail_available"] for row in response["runs"])


def test_recent_runs_batches_detail_availability_and_preserves_mixed_truth() -> None:
    client = make_client()
    login(client)
    in_process = client.post("/v1/analyze", json={"symbol": "ETH"}).json()
    availability_calls: list[tuple[list[str], str]] = []

    class DurableRepository:
        def recent_runs_for_origin(self, limit: int, *, prediction_origin: str) -> list[dict]:
            return [
                {
                    "run_id": in_process["run_id"],
                    "symbol": "ETH",
                    "analysis_mode": "METRICS_ONLY",
                    "as_of_utc": "2026-08-27T00:00:00Z",
                    "analysis_hash": in_process["analysis_hash"],
                },
                {
                    "run_id": "durable-with-detail",
                    "symbol": "BTC",
                    "analysis_mode": "METRICS_ONLY",
                    "as_of_utc": "2026-08-27T00:00:00Z",
                    "analysis_hash": "durable-hash",
                },
                {
                    "run_id": "durable-without-detail",
                    "symbol": "SOL",
                    "analysis_mode": "METRICS_ONLY",
                    "as_of_utc": "2026-08-27T00:00:00Z",
                    "analysis_hash": "missing-hash",
                },
            ]

        def run_ids_with_detail(
            self, run_ids: list[str], *, prediction_origin: str
        ) -> set[str]:
            availability_calls.append((run_ids, prediction_origin))
            return {"durable-with-detail"}

        def persistence_status(self) -> str:
            return "OK"

    client.app.state.persistence_repository = DurableRepository()

    payload = client.get("/v1/runs").json()

    assert payload["source"] == "durable"
    assert availability_calls == [
        (
            ["durable-with-detail", "durable-without-detail"],
            "USER_REQUESTED",
        )
    ]
    assert {
        row["run_id"]: row["detail_available"] for row in payload["runs"]
    } == {
        in_process["run_id"]: True,
        "durable-with-detail": True,
        "durable-without-detail": False,
    }


def test_recent_runs_falls_back_user_only_when_persistence_raises() -> None:
    client = make_client()
    login(client)
    store = client.app.state.run_store
    base = {
        "symbol": "BTC",
        "normalized_symbol": "BTC/USDT",
        "analysis_mode": "METRICS_ONLY",
        "as_of_utc": "2026-08-27T00:00:00Z",
        "analysis_hash": "hash",
        "timeframes": {"primary": "4H"},
        "data_quality": {"data_source": "in_process_feed", "is_live_data": True},
    }
    store.put("user-run", {**base, "run_id": "user-run"}, prediction_origin="USER_REQUESTED")
    store.put("smoke-run", {**base, "run_id": "smoke-run"}, prediction_origin="CONTROLLED_SMOKE")

    class UnavailableRepository:
        def recent_runs_for_origin(self, limit: int, *, prediction_origin: str) -> list[dict]:
            raise RuntimeError("unavailable")

    client.app.state.persistence_repository = UnavailableRepository()

    payload = client.get("/v1/runs").json()

    assert payload["source"] == "in_process"
    assert [row["run_id"] for row in payload["runs"]] == ["user-run"]
    assert payload["runs"][0]["primary_timeframe"] == "4H"
    assert payload["runs"][0]["normalized_symbol"] == "BTC/USDT"
    assert payload["runs"][0]["data_source"] == "in_process_feed"
    assert payload["runs"][0]["is_live_data"] is True
    assert payload["runs"][0]["prediction_origin"] == "USER_REQUESTED"
    assert payload["runs"][0]["detail_available"] is True
    assert payload["runs"][0]["history_retention"] == "SESSION_MEMORY"


def test_debug_export_requires_dev_session_and_is_sanitized() -> None:
    client = make_client()
    login(client)
    analyze = client.post("/v1/analyze", json={"symbol": "BTC", "analysis_mode": "NEWS_ADDON"})
    run_id = analyze.json()["run_id"]

    unauthorized = client.get(f"/v1/debug/export/{run_id}")
    assert unauthorized.status_code == 401

    dev_login(client)
    exported = client.get(f"/v1/debug/export/{run_id}")
    assert exported.status_code == 200
    payload_text = json.dumps(exported.json())
    assert "operator-test-code" not in payload_text
    assert "dev-test-code" not in payload_text
    assert "test-signing-key" not in payload_text
    assert "full article" not in payload_text.lower()
    assert exported.json()["debug_pack_version"] == "sprint1"


def test_debug_run_listing_and_lookup_require_dev_session() -> None:
    client = make_client()
    login(client)
    analyze = client.post("/v1/analyze", json={"symbol": "BTC"})
    run_id = analyze.json()["run_id"]

    unauthorized = client.get("/v1/debug/runs")
    assert unauthorized.status_code == 401

    dev_login(client)
    listing = client.get("/v1/debug/runs")
    assert listing.status_code == 200
    assert listing.json()["runs"][0]["run_id"] == run_id

    lookup = client.get(f"/v1/debug/runs/{run_id}")
    assert lookup.status_code == 200
    assert lookup.json()["run_id"] == run_id
