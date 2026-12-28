from __future__ import annotations

import random
import string

import pytest

from crypto_probability_engine.normalizers.symbols import SymbolNormalizationError, normalize_symbol


@pytest.mark.parametrize(
    ("raw", "display", "binance", "okx"),
    [
        ("BTC", "BTC/USDT", "BTCUSDT", "BTC-USDT"),
        ("BTCUSDT", "BTC/USDT", "BTCUSDT", "BTC-USDT"),
        ("ETH-USDT", "ETH/USDT", "ETHUSDT", "ETH-USDT"),
        ("eth-usdt", "ETH/USDT", "ETHUSDT", "ETH-USDT"),
        ("SOLUSDT", "SOL/USDT", "SOLUSDT", "SOL-USDT"),
        ("SUI/USDT", "SUI/USDT", "SUIUSDT", "SUI-USDT"),
    ],
)
def test_normalize_supported_symbols(raw: str, display: str, binance: str, okx: str) -> None:
    normalized = normalize_symbol(raw)
    assert normalized.display == display
    assert normalized.provider_symbols["binance"] == binance
    assert normalized.provider_symbols["okx"] == okx


@pytest.mark.parametrize("raw", ["", "BTC/EUR", "BTC-", "$BTC"])
def test_invalid_symbols_fail_closed(raw: str) -> None:
    with pytest.raises(SymbolNormalizationError):
        normalize_symbol(raw)


# Audit finding F3 (2026-12-29): the eight one-letter coins that Binance lists.
ONE_LETTER_COINS = ("A", "C", "F", "G", "S", "T", "U", "W")


@pytest.mark.parametrize("coin", ONE_LETTER_COINS)
@pytest.mark.parametrize(
    "form",
    ["{0}", "{0}/USDT", "{0}-USDT", "{0}_USDT", "{0}USDT", " {0}/usdt ", "{1}", "{1}usdt",
     "{1}-usdt"],
)
def test_a_one_letter_coin_is_read_in_every_form(coin: str, form: str) -> None:
    normalized = normalize_symbol(form.format(coin, coin.lower()))
    assert normalized.display == f"{coin}/USDT"
    assert (normalized.base, normalized.quote) == (coin, "USDT")
    assert normalized.provider_symbols == {"binance": f"{coin}USDT", "okx": f"{coin}-USDT"}


def test_every_name_the_normalizer_gives_is_read_again_as_itself() -> None:
    """A stored forecast, a watchlist entry and the scoring job all carry the display name. If the
    normalizer refuses its own answer, the forecast is never scored."""

    drawn = random.Random(20261229)
    letters = string.ascii_uppercase + string.digits
    bases = [*letters, *ONE_LETTER_COINS, "USD", "USDTB", "BUSDT", "XUSDT", "1000SATS"]
    bases += [
        "".join(drawn.choices(letters, k=length)) for length in range(1, 13) for _ in range(200)
    ]
    for base in bases:
        read = set()
        for typed in (f"{base}/USDT", f"{base}-USDT", f"{base}_USDT", f"{base}USDT"):
            first = normalize_symbol(typed)
            again = normalize_symbol(first.display)
            assert (again.display, again.base, again.quote, again.provider_symbols) == (
                first.display, first.base, first.quote, first.provider_symbols), typed
            read.add(first.display)
        assert read == {f"{base}/USDT"}


def test_no_accepted_text_gives_a_name_that_is_refused_later() -> None:
    """The same rule from the other side: any text at all, accepted or not."""

    drawn = random.Random(12)
    accepted = 0
    for _ in range(20_000):
        pieces = drawn.choices(["A", "S", "9", "USDT", "EUR", "/", "-", "_", " ", "$"], k=7)
        pieces += drawn.choices(string.ascii_uppercase, k=drawn.randrange(0, 14))
        drawn.shuffle(pieces)
        text = "".join(pieces[: drawn.randrange(1, len(pieces) + 1)])
        try:
            first = normalize_symbol(text)
        except SymbolNormalizationError:
            continue
        accepted += 1
        assert normalize_symbol(first.display).display == first.display, text
        assert 1 <= len(first.base) <= 12, text
    assert accepted > 1_000


@pytest.mark.parametrize(
    "raw",
    [
        "", " ", "USDT", "usdt", "USDT/USDT", "USDT-USDT", "USDTUSDT",  # no coin
        "/USDT", "-USDT", "_USDT", "S/", "S-", "S//USDT", "S/USDT/USDT", "S-/USDT",
        "S/EUR", "S-BTC", "S/U", "BTC/T", "BTC/USD", "BTC/USDC",  # another quote
        "ABCDEFGHIJKLM", "ABCDEFGHIJKLM/USDT", "ABCDEFGHIJKLM-USDT", "ABCDEFGHIJKLMUSDT",  # 13
        "$", "$S", "S.", "S S", "S:USDT", "币安人生USDT", "\u0416/USDT",  # other characters
    ],
)
def test_what_was_refused_for_another_reason_stays_refused(raw: str) -> None:
    with pytest.raises(SymbolNormalizationError):
        normalize_symbol(raw)


def test_a_name_of_twelve_characters_is_the_longest() -> None:
    assert normalize_symbol("ABCDEFGHIJKLUSDT").display == "ABCDEFGHIJKL/USDT"
    assert normalize_symbol("ABCDEFGHIJKL").display == "ABCDEFGHIJKL/USDT"
