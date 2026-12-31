from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from crypto_probability_engine.adapters import provider_selection
from crypto_probability_engine.adapters.provider_selection import (
    ProviderSelectionError,
    clear_provider_cache,
    select_market_data,
)
from crypto_probability_engine.adapters.symbol_universe import ProviderSymbolUniverse
from crypto_probability_engine.adapters.types import MarketSnapshot, ProviderError
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.normalizers.symbols import normalize_symbol
from tests.fixtures.market_data import FIXED_NOW, make_snapshot


class FakeAdapter:
    def __init__(
        self,
        name: str,
        snapshot: MarketSnapshot | None = None,
        *,
        fail_code: str | None = None,
        universe: frozenset[str] | None = None,
        unreadable: bool = False,
    ) -> None:
        self.name = name
        self.snapshot = snapshot
        self.fail_code = fail_code
        self.calls = 0
        self.universe_calls = 0
        self.unreadable = unreadable
        self.universe = universe or frozenset({"BTC/USDT", "ETH/USDT"})

    def fetch_market_snapshot(self, symbol, timeframe: str) -> MarketSnapshot:
        self.calls += 1
        if self.fail_code:
            raise ProviderError(self.fail_code, "fake provider failure", provider=self.name)
        assert self.snapshot is not None
        return self.snapshot

    def fetch_symbol_universe(self) -> ProviderSymbolUniverse:
        self.universe_calls += 1
        if self.unreadable:
            raise ProviderError("PROVIDER_DEGRADED", "Unreadable listing", provider=self.name)
        return ProviderSymbolUniverse(provider=self.name, symbols=self.universe)


def live_settings(
    *,
    priority: tuple[str, ...] = ("binance", "okx"),
    cross_provider_required: bool = False,
) -> Settings:
    return Settings(
        data_mode="live",
        provider_priority=priority,
        candle_cache_ttl_seconds=0,
        cross_provider_required=cross_provider_required,
    )


def test_both_providers_ok_returns_cross_provider_live() -> None:
    symbol = normalize_symbol("BTC")
    result = select_market_data(
        symbol,
        "4H",
        settings=live_settings(),
        providers=[
            FakeAdapter("binance", make_snapshot(provider="binance")),
            FakeAdapter("okx", make_snapshot(provider="okx")),
        ],
    )

    assert result.snapshot.provider == "binance"
    assert result.data_quality["data_source"] == "CROSS_PROVIDER"
    assert result.data_quality["is_live_data"] is True
    assert result.provider_state["active_provider"] == "cross_provider"
    assert result.provider_state["cross_provider_state"] == "COHERENT"
    assert result.provider_state["fallback_to_single_provider"] is False


def test_single_provider_ok_returns_live_with_warning() -> None:
    symbol = normalize_symbol("BTC")
    result = select_market_data(
        symbol,
        "4H",
        settings=live_settings(),
        providers=[
            FakeAdapter("binance", make_snapshot(provider="binance")),
            FakeAdapter("okx", fail_code="PROVIDER_DEGRADED"),
        ],
    )

    assert result.data_quality["data_source"] == "BINANCE_PUBLIC"
    assert result.data_quality["is_live_data"] is True
    assert "Single-provider live data" in result.data_quality["warnings"][0]
    assert "okx" in result.data_quality["provider_failures"]


def test_both_providers_fail_returns_unavailable_without_fixture() -> None:
    symbol = normalize_symbol("BTC")
    with pytest.raises(ProviderSelectionError) as excinfo:
        select_market_data(
            symbol,
            "4H",
            settings=live_settings(),
            providers=[
                FakeAdapter("binance", fail_code="PROVIDER_DEGRADED"),
                FakeAdapter("okx", fail_code="PROVIDER_DEGRADED"),
            ],
        )

    assert excinfo.value.data_quality["data_source"] == "UNAVAILABLE"
    assert excinfo.value.data_quality["is_live_data"] is False
    assert "FIXTURE_DEMO" not in str(excinfo.value.data_quality)
    error = excinfo.value
    assert error.refused == ()
    assert error == ProviderSelectionError(
        error.code, error.message, error.provider_state, error.data_quality
    )
    assert str(error) == "No live public provider produced valid data."


@pytest.mark.parametrize(
    ("refusal", "reason"),
    [
        ("short", "INSUFFICIENT_DATA"),
        ("hole", "SCHEMA_VALIDATION_FAILED"),
        ("stale", "STALE_CANDLES"),
    ],
)
def test_snapshot_is_kept_when_the_ordinary_check_refuses_it(refusal, reason) -> None:
    snapshot = make_snapshot(provider="binance")
    if refusal == "short":
        snapshot = replace(snapshot, candles=snapshot.candles[-5:])
    elif refusal == "hole":
        snapshot = replace(snapshot, candles=(*snapshot.candles[:-2], snapshot.candles[-1]))
    else:
        snapshot = replace(snapshot, as_of_utc=snapshot.as_of_utc + timedelta(days=2))

    with pytest.raises(ProviderSelectionError) as excinfo:
        select_market_data(
            normalize_symbol("BTC"),
            "4H",
            settings=live_settings(priority=("binance",)),
            providers=[FakeAdapter("binance", snapshot)],
        )

    assert reason in excinfo.value.data_quality["provider_failures"]["binance"]
    assert excinfo.value.refused == (snapshot,)


@pytest.mark.parametrize("valid_binance", [False, True])
def test_unused_snapshots_follow_provider_priority(valid_binance) -> None:
    binance = make_snapshot(provider="binance", count=210 if valid_binance else 5)
    okx = make_snapshot(provider="okx", count=5)
    with pytest.raises(ProviderSelectionError) as excinfo:
        select_market_data(
            normalize_symbol("BTC"),
            "4H",
            settings=live_settings(cross_provider_required=True),
            providers=[FakeAdapter("okx", okx), FakeAdapter("binance", binance)],
        )

    assert excinfo.value.refused == (binance, okx)


def test_provider_disagreement_uses_single_live_provider_when_optional() -> None:
    symbol = normalize_symbol("BTC")
    result = select_market_data(
        symbol,
        "4H",
        settings=live_settings(cross_provider_required=False),
        providers=[
            FakeAdapter("binance", make_snapshot(provider="binance")),
            FakeAdapter("okx", make_snapshot(provider="okx", close_shift=10.0)),
        ],
    )

    assert result.snapshot.provider == "binance"
    assert result.data_quality["data_source"] == "BINANCE_PUBLIC"
    assert result.data_quality["is_live_data"] is True
    assert result.data_quality["cross_provider_state"] == "DATA_CONFLICT"
    assert result.data_quality["fallback_to_single_provider"] is True
    assert result.provider_state["status"] == "DEGRADED"
    assert result.provider_state["active_provider"] == "binance"
    assert result.provider_state["fallback_to_single_provider"] is True
    assert any(
        "cross-provider confirmation is optional" in warning
        for warning in result.data_quality["warnings"]
    )


def test_provider_disagreement_blocks_when_cross_provider_required() -> None:
    symbol = normalize_symbol("BTC")
    binance = make_snapshot(provider="binance")
    okx = make_snapshot(provider="okx", close_shift=10.0)
    with pytest.raises(ProviderSelectionError) as excinfo:
        select_market_data(
            symbol,
            "4H",
            settings=live_settings(cross_provider_required=True),
            providers=[
                FakeAdapter("binance", binance),
                FakeAdapter("okx", okx),
            ],
        )

    assert excinfo.value.code.value == "DATA_CONFLICT"
    assert excinfo.value.data_quality["data_source"] == "DEGRADED"
    assert excinfo.value.data_quality["is_live_data"] is False
    assert excinfo.value.provider_state["fallback_to_single_provider"] is False
    assert excinfo.value.refused == (binance, okx)


def test_fixture_mode_is_explicit_and_marked_demo() -> None:
    result = select_market_data(
        normalize_symbol("BTC"),
        "4H",
        settings=Settings(data_mode="fixture"),
    )

    assert result.snapshot.provider == "fixture"
    assert result.data_quality["data_source"] == "FIXTURE_DEMO"
    assert result.data_quality["is_live_data"] is False


def test_live_cache_reuses_provider_snapshot_within_ttl(monkeypatch) -> None:
    clear_provider_cache()
    # The fixture's candles end at FIXED_NOW: the clock must stand inside the candle after them.
    monkeypatch.setattr(provider_selection, "utc_now", lambda: FIXED_NOW)
    symbol = normalize_symbol("BTC")
    adapter = FakeAdapter("binance", make_snapshot(provider="binance"))
    settings = Settings(
        data_mode="live",
        provider_priority=("binance",),
        candle_cache_ttl_seconds=60,
    )

    first = select_market_data(symbol, "4H", settings=settings, providers=[adapter])
    second = select_market_data(symbol, "4H", settings=settings, providers=[adapter])

    assert first.snapshot == second.snapshot
    assert adapter.calls == 1


def test_symbol_universe_allows_sol_when_both_providers_support_it() -> None:
    clear_provider_cache()
    symbol = normalize_symbol("SOLUSDT")
    universe = frozenset({"BTC/USDT", "SOL/USDT"})
    result = select_market_data(
        symbol,
        "4H",
        settings=live_settings(),
        providers=[
            FakeAdapter(
                "binance",
                make_snapshot(provider="binance", symbol="SOL/USDT"),
                universe=universe,
            ),
            FakeAdapter(
                "okx",
                make_snapshot(provider="okx", symbol="SOL/USDT"),
                universe=universe,
            ),
        ],
    )

    assert result.data_quality["symbol_availability"] == "BOTH_PROVIDERS"
    assert result.data_quality["data_source"] == "CROSS_PROVIDER"


def test_provider_only_symbol_allowed_when_cross_provider_optional() -> None:
    clear_provider_cache()
    symbol = normalize_symbol("SUI/USDT")
    result = select_market_data(
        symbol,
        "4H",
        settings=live_settings(cross_provider_required=False),
        providers=[
            FakeAdapter(
                "binance",
                make_snapshot(provider="binance", symbol="SUI/USDT"),
                universe=frozenset({"SUI/USDT"}),
            ),
            FakeAdapter("okx", make_snapshot(provider="okx"), universe=frozenset({"BTC/USDT"})),
        ],
    )

    assert result.snapshot.provider == "binance"
    assert result.data_quality["symbol_availability"] == "BINANCE_ONLY"
    assert result.data_quality["data_source"] == "BINANCE_PUBLIC"
    assert any(
        "Single-provider live data" in warning for warning in result.data_quality["warnings"]
    )


def test_provider_only_symbol_blocks_when_cross_provider_required() -> None:
    clear_provider_cache()
    symbol = normalize_symbol("SUI/USDT")
    with pytest.raises(ProviderSelectionError) as excinfo:
        select_market_data(
            symbol,
            "4H",
            settings=live_settings(cross_provider_required=True),
            providers=[
                FakeAdapter(
                    "binance",
                    make_snapshot(provider="binance", symbol="SUI/USDT"),
                    universe=frozenset({"SUI/USDT"}),
                ),
                FakeAdapter(
                    "okx",
                    make_snapshot(provider="okx"),
                    universe=frozenset({"BTC/USDT"}),
                ),
            ],
        )

    assert excinfo.value.data_quality["symbol_availability"] == "BINANCE_ONLY"
    assert excinfo.value.provider_state["fallback_to_single_provider"] is False


def test_unsupported_symbol_rejected_by_universe() -> None:
    clear_provider_cache()
    with pytest.raises(ProviderSelectionError) as excinfo:
        select_market_data(
            normalize_symbol("NOPE/USDT"),
            "4H",
            settings=live_settings(),
            providers=[
                FakeAdapter("binance", make_snapshot(provider="binance"), universe=frozenset()),
                FakeAdapter("okx", make_snapshot(provider="okx"), universe=frozenset()),
            ],
        )

    assert excinfo.value.code.value == "INVALID_SYMBOL"
    assert excinfo.value.data_quality["symbol_availability"] == "UNSUPPORTED"


def test_symbol_universe_cache_prevents_repeated_provider_calls() -> None:
    clear_provider_cache()
    symbol = normalize_symbol("SOL")
    adapter = FakeAdapter(
        "binance",
        make_snapshot(provider="binance", symbol="SOL/USDT"),
        universe=frozenset({"SOL/USDT"}),
    )
    settings = Settings(
        data_mode="live",
        provider_priority=("binance",),
        candle_cache_ttl_seconds=0,
        symbol_universe_cache_ttl_seconds=60,
    )

    select_market_data(symbol, "4H", settings=settings, providers=[adapter])
    select_market_data(symbol, "4H", settings=settings, providers=[adapter])

    assert adapter.universe_calls == 1
    assert adapter.calls == 2


@pytest.mark.parametrize(
    ("binance", "okx", "availability", "calls"),
    [
        ("listed", "listed", "BOTH_PROVIDERS", (1, 1)),
        ("listed", "absent", "BINANCE_ONLY", (1, 0)),
        ("listed", "unreadable", "TO_VERIFY", (1, 1)),
        ("absent", "listed", "OKX_ONLY", (0, 1)),
        ("absent", "absent", "UNSUPPORTED", (0, 0)),
        ("absent", "unreadable", "TO_VERIFY", (1, 1)),
        ("unreadable", "listed", "TO_VERIFY", (1, 1)),
        ("unreadable", "absent", "TO_VERIFY", (1, 1)),
        ("unreadable", "unreadable", "TO_VERIFY", (1, 1)),
    ],
)
def test_listing_matrix(binance, okx, availability, calls) -> None:
    providers = [
        FakeAdapter(
            name,
            make_snapshot(provider=name),
            universe=frozenset({"BTC/USDT" if state == "listed" else "ETH/USDT"}),
            unreadable=state == "unreadable",
        )
        for name, state in (("binance", binance), ("okx", okx))
    ]
    clear_provider_cache()
    try:
        if availability == "UNSUPPORTED":
            with pytest.raises(ProviderSelectionError) as excinfo:
                select_market_data(
                    normalize_symbol("BTC"), "4H", settings=live_settings(), providers=providers
                )
            quality = excinfo.value.data_quality
        else:
            quality = select_market_data(
                normalize_symbol("BTC"), "4H", settings=live_settings(), providers=providers
            ).data_quality
        assert quality["symbol_availability"] == availability
        assert tuple(provider.calls for provider in providers) == calls
    finally:
        clear_provider_cache()
