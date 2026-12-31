from __future__ import annotations

from fastapi.testclient import TestClient

from crypto_probability_engine.adapters.symbol_universe import SymbolResolution
from crypto_probability_engine.api.app import create_app
from crypto_probability_engine.api.auth import dev_limiter, hash_code, session_limiter
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.persistence.repository import InMemoryPersistenceRepository


def make_client() -> TestClient:
    session_limiter.reset()
    dev_limiter.reset()
    settings = Settings(
        access_code_hash=hash_code("operator-test-code"),
        session_signing_key="test-signing-key",
        session_cookie_secure=False,
        data_mode="fixture",
    )
    return TestClient(create_app(settings))


def login(client: TestClient) -> None:
    response = client.post("/v1/auth/login", json={"code": "operator-test-code"})
    assert response.status_code == 200


def test_watchlist_requires_session() -> None:
    client = make_client()
    response = client.get("/v1/watchlist")
    assert response.status_code == 401


def test_watchlist_crud_uses_in_memory_fallback_and_normalizer() -> None:
    client = make_client()
    login(client)

    empty = client.get("/v1/watchlist")
    assert empty.status_code == 200
    assert empty.json() == {"symbols": [], "persistence_status": "STATELESS"}

    created = client.post("/v1/watchlist", json={"symbol": "btc"})
    assert created.status_code == 200
    assert created.json()["symbols"] == ["BTC/USDT"]
    assert created.json()["persistence_status"] == "STATELESS"

    duplicate = client.post("/v1/watchlist", json={"symbol": "BTC/USDT"})
    assert duplicate.status_code == 200
    assert duplicate.json()["symbols"] == ["BTC/USDT"]

    removed = client.delete("/v1/watchlist/BTC/USDT")
    assert removed.status_code == 200
    assert removed.json()["symbols"] == []


def test_a_one_letter_coin_can_be_added_and_removed_by_its_stored_name() -> None:
    """Audit finding F3: typed as SUSDT it was stored as S/USDT, which the removal then refused."""

    client = make_client()
    login(client)
    created = client.post("/v1/watchlist", json={"symbol": "SUSDT"})
    assert created.json()["symbols"] == ["S/USDT"]
    assert client.post("/v1/watchlist", json={"symbol": "S"}).json()["symbols"] == ["S/USDT"]
    removed = client.delete("/v1/watchlist/S/USDT")
    assert removed.status_code == 200
    assert removed.json()["symbols"] == []


def test_watchlist_rejects_invalid_symbol() -> None:
    client = make_client()
    login(client)
    response = client.post("/v1/watchlist", json={"symbol": "$NOPE"})
    assert response.status_code == 400
    assert response.json()["detail"]["error"]["code"] == "INVALID_SYMBOL"


def test_watchlist_degrades_to_in_memory_repository_quickly() -> None:
    class DegradedRepository(InMemoryPersistenceRepository):
        def persistence_status(self) -> str:
            return "UNAVAILABLE"

        def add_watchlist(self, symbol: str, operator_id: str = "operator") -> str:
            super().add_watchlist(symbol, operator_id)
            return "UNAVAILABLE"

        def remove_watchlist(self, symbol: str, operator_id: str = "operator") -> str:
            super().remove_watchlist(symbol, operator_id)
            return "UNAVAILABLE"

    client = make_client()
    client.app.state.persistence_repository = DegradedRepository()
    login(client)
    response = client.post("/v1/watchlist", json={"symbol": "BTC"})
    assert response.status_code == 200
    assert response.json()["symbols"] == ["BTC/USDT"]
    assert response.json()["persistence_status"] == "UNAVAILABLE"


def test_live_watchlist_uses_symbol_universe_validation(monkeypatch) -> None:
    session_limiter.reset()
    dev_limiter.reset()
    settings = Settings(
        access_code_hash=hash_code("operator-test-code"),
        session_signing_key="test-signing-key",
        session_cookie_secure=False,
        data_mode="live",
    )

    def fake_resolve(symbol, providers, *, ttl_seconds):
        return SymbolResolution(
            symbol=symbol,
            availability="BOTH_PROVIDERS" if symbol.base == "SOL" else "UNSUPPORTED",
            providers=("binance", "okx") if symbol.base == "SOL" else (),
        )

    monkeypatch.setattr(
        "crypto_probability_engine.api.app.resolve_symbol_availability",
        fake_resolve,
    )
    client = TestClient(create_app(settings))
    login(client)

    accepted = client.post("/v1/watchlist", json={"symbol": "SOLUSDT"})
    rejected = client.post("/v1/watchlist", json={"symbol": "NOPE"})

    assert accepted.status_code == 200
    assert accepted.json()["symbols"] == ["SOL/USDT"]
    assert rejected.status_code == 400
    assert rejected.json()["detail"]["error"]["code"] == "INVALID_SYMBOL"
