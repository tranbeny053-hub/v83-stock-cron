"""Audit finding F6 (2026-12-29): "đã đối chiếu" only for the candle that was compared.

Just after a close one exchange may have the newest closed candle while the other has not. The two
are then compared on the candle before, and the first screen said that the newest price had been
checked. Whole analyses of AVAX on 1H through both public adapters; the exchanges and the clock are
stand-ins.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from crypto_probability_engine.adapters import candle_history, provider_selection, public_market
from crypto_probability_engine.adapters.provider_selection import clear_provider_cache
from crypto_probability_engine.api import analysis_service
from crypto_probability_engine.api.schemas import AnalysisRequest
from crypto_probability_engine.config.settings import Settings
from crypto_probability_engine.persistence.run_store import InMemoryRunStore

NOW = datetime(2027, 1, 5, 7, 1, tzinfo=UTC)
HOUR = 3600
FORMING = int(NOW.timestamp()) // HOUR  # the newest closed candle is the one before it
CHECKED = "Giá Binance, đã đối chiếu OKX."
# PROVISIONAL wording: the owner approves it.
OLDER = (
    "Giá Binance. OKX chưa có cây nến mới nhất, nên app mới đối chiếu được cây nến trước đó."
)
CONFLICT = "Hai sàn báo giá lệch nhau quá mức cho phép; app dùng giá của Binance."


@pytest.fixture(autouse=True)
def offline(monkeypatch) -> Iterator[None]:
    for module in (public_market, candle_history, analysis_service, provider_selection):
        monkeypatch.setattr(module, "utc_now", lambda: NOW)
    monkeypatch.setattr(analysis_service, "_stamp_clock", lambda: NOW)
    monkeypatch.setattr(provider_selection, "time", SimpleNamespace(monotonic=NOW.timestamp))
    clear_provider_cache()
    yield
    clear_provider_cache()


def analyse(
    monkeypatch, *, newest: dict[str, str], late: str | None = None,
    priority: tuple[str, ...] = ("binance", "okx"),
) -> dict:
    """``newest``: each exchange's newest close (every older one is 1). ``late``: the exchange that
    does not have that candle yet."""

    def close(bar: int, venue: str) -> str:
        return newest[venue] if bar == FORMING - 1 else "1"

    def answer(self, *, path, params, **_other):
        if path.endswith("exchangeInfo"):
            return {"symbols": [{"baseAsset": "AVAX", "quoteAsset": "USDT", "status": "TRADING"}]}
        if path.endswith("public/instruments"):
            return {"code": "0", "data": [{"instType": "SPOT", "state": "live", "baseCcy": "AVAX",
                                           "quoteCcy": "USDT", "instId": "AVAX-USDT"}]}
        if path.endswith("klines"):
            # Binance's last row is the forming candle; a late answer still has the one before.
            last = FORMING - 1 if late == "binance" else FORMING
            return [
                [bar * HOUR * 1000, "1", "1.2", "0.9", close(bar, "binance"), "9"]
                for bar in range(last - params["limit"] + 1, last + 1)
            ]
        if path.endswith("market/candles"):
            forming = {FORMING, FORMING - 1} if late == "okx" else {FORMING}
            return {"code": "0", "data": [
                [str(bar * HOUR * 1000), "1", "1.2", "0.9", close(bar, "okx"), "9", "9", "9",
                 "0" if bar in forming else "1"]
                for bar in range(FORMING, FORMING - int(params["limit"]), -1)
            ]}
        book = {"bids": [["1", "200"]], "asks": [["1.001", "200"]]}
        if path.endswith("market/books"):
            return {"code": "0", "data": [book]}
        if path.endswith("depth"):
            return book
        raise public_market.ProviderError("PROVIDER_DEGRADED", "not served here", provider="x")

    monkeypatch.setattr(public_market.PublicHttpClient, "get_json", answer)
    return analysis_service.analyze_request(
        AnalysisRequest(symbol="AVAX", timeframe="1H"),
        settings=Settings(data_mode="live", provider_priority=priority),
        run_store=InMemoryRunStore(),
    )


def data_line(payload: dict) -> tuple[str, str, str]:
    line = payload["first_screen"]["data"]
    assert line["label"] == "Dữ liệu:"
    return line["word"], line["tone"], line["text"]


def test_case_a_both_have_the_newest_candle_and_agree(monkeypatch) -> None:
    payload = analyse(monkeypatch, newest={"binance": "1", "okx": "1"})
    assert payload["provider_state"]["cross_provider_state"] == "COHERENT"
    assert data_line(payload) == ("TỐT.", "ok", CHECKED)


def test_case_b_okx_lacks_the_newest_candle(monkeypatch) -> None:
    payload = analyse(monkeypatch, newest={"binance": "1.15", "okx": "1"}, late="okx")
    (check,) = payload["provider_state"]["cross_provider_checks"]
    assert (check["status"], check["aligned_close_time_utc"]) == ("OK", "2027-01-05T06:00:00Z")
    assert payload["decision_view"]["time"]["reference_close_utc"].startswith("2027-01-05T07:00")
    assert data_line(payload) == ("TỐT.", "ok", OLDER)
    # Only the sentence differs: what the analysis holds and decides is what it was.
    assert payload["provider_state"]["cross_provider_state"] == "COHERENT"
    assert payload["data_quality"]["data_source"] == "CROSS_PROVIDER"
    assert payload["decision_view"]["data"]["state"] == "OK"
    assert payload["decision_view"]["data"]["venue"] == "cross_provider"
    assert set(payload["first_screen"]) == {"schema", "data", "no_trade", "old_chances"}
    assert set(payload["first_screen"]["data"]) == {"label", "word", "tone", "text"}


def test_case_b_also_when_the_unchecked_candle_has_the_same_price(monkeypatch) -> None:
    payload = analyse(monkeypatch, newest={"binance": "1", "okx": "1"}, late="okx")
    assert data_line(payload) == ("TỐT.", "ok", OLDER)


def test_case_c_okx_has_the_newest_candle_and_disagrees(monkeypatch) -> None:
    payload = analyse(monkeypatch, newest={"binance": "1.15", "okx": "1"})
    assert payload["provider_state"]["cross_provider_state"] == "DATA_CONFLICT"
    assert data_line(payload) == ("YẾU.", "warn", CONFLICT)


def test_the_shown_exchange_is_the_late_one_so_its_newest_candle_was_compared(monkeypatch) -> None:
    payload = analyse(monkeypatch, newest={"binance": "1", "okx": "1.15"}, late="binance")
    assert payload["decision_view"]["time"]["reference_close_utc"].startswith("2027-01-05T06:00")
    assert data_line(payload) == ("TỐT.", "ok", CHECKED)


def test_the_sentence_names_the_exchanges_by_their_role(monkeypatch) -> None:
    payload = analyse(
        monkeypatch, newest={"binance": "1", "okx": "1"}, late="binance",
        priority=("okx", "binance"),
    )
    assert data_line(payload)[2] == (
        "Giá OKX. Binance chưa có cây nến mới nhất, "
        "nên app mới đối chiếu được cây nến trước đó."
    )
