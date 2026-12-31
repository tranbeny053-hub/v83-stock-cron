import ast
import hashlib
import inspect
import json
import sys
from dataclasses import replace
from decimal import Context, Decimal, localcontext
from pathlib import Path

import pytest

from crypto_probability_engine.quant import shares_constants, shares_estimator
from crypto_probability_engine.quant.shares_constants import (
    SHARES_CONSTANTS_SHA256,
    load_shares_constants,
)
from crypto_probability_engine.quant.shares_estimator import SharesInput, estimate_shares
from tests.fixtures.shares.cases_300 import TFS, all_cases, digest

_EXPECTED = json.loads(
    (Path(__file__).parents[1] / "fixtures" / "shares" / "expected.json").read_bytes()
)["cases"]
_NOW = 1_767_225_600_000
_HOUR = 3_600_000
_BASE = SharesInput("1H", _NOW, None, "0.0021", "BINANCE", False, False, (), {})
_EXACT = ("K_used", "T", "D", "candles", "missing", "rung", "size_from", "from_ms", "end_ms")


@pytest.fixture(scope="module")
def constants():
    loaded = load_shares_constants()
    assert loaded is not None
    return loaded


@pytest.fixture(scope="module")
def cases(constants):
    generated = {case["id"]: case for case in all_cases(constants)}
    assert len(generated) == len(_EXPECTED) == 371
    return generated


def _request(case):
    finer = dict(case.get("finer", {}))
    if case.get("daily"):
        finer["1D"] = case["daily"]
    return SharesInput(
        timeframe=case["timeframe"],
        request_time_ms=case["request_time_ms"],
        request_price=case["request_price"],
        band=case["band"],
        venue=case["venue"],
        pegged=case["listed_pegged"],
        short_request=case["short_request"],
        rows=case["candles"],
        finer=finer,
    )


def _assert_shares(result):
    assert abs(result.p_up + result.p_down + result.p_still - 1) <= 1e-12
    assert result.p_up == result.p_down
    assert 0.0005 <= result.p_still <= 0.9995


@pytest.mark.parametrize("fixture", _EXPECTED, ids=[row["id"] for row in _EXPECTED])
def test_reference_case(fixture, cases, constants):
    case = cases[fixture["id"]]
    assert digest(case) == fixture["case_sha256"]
    want = fixture["expected"]
    actual = estimate_shares(_request(case), constants)
    assert actual.flags == tuple(want["flags"])
    for field in _EXACT:
        assert getattr(actual, field) == want[field], field
    assert [actual.shown_up, actual.shown_down, actual.shown_still] == want["shown"]
    for field in ("p_up", "p_down", "p_still", "g", "expected_still", "delta"):
        expected = want["E" if field == "expected_still" else field]
        value = getattr(actual, field)
        if expected is None:
            assert value is None
        else:
            assert value == pytest.approx(expected, abs=1e-9, rel=0), field
    _assert_shares(actual)


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({}, id="nothing"),
        pytest.param({"band": "missing", "request_price": "NaN"}, id="invalid-band-and-price"),
        pytest.param({"band": Decimal("sNaN"), "request_price": True}, id="invalid-numeric-types"),
        pytest.param({"rows": [None, [], [0], "candle", {}]}, id="malformed-rows"),
        pytest.param({"rows": [[_NOW - _HOUR + 1, 1, 1, 1, 1, 1]]}, id="off-grid"),
        pytest.param({"rows": [[_NOW, 1, 1, 1, 1, 1]]}, id="open-candle"),
        pytest.param({"rows": [[_NOW - _HOUR, 1, 1, 1, 1, 0]]}, id="no-trade"),
        pytest.param(
            {"rows": [[_NOW - _HOUR, 1, 1, 1, 1, 1], [_NOW - _HOUR, 1, 1, 1, 1, 0]]},
            id="conflicting-rows",
        ),
        pytest.param(
            {"rows": [[_NOW - _HOUR, "0.000000001", 1e7, 1e-9, 1e7, 1]]},
            id="price-range",
        ),
        pytest.param(
            {"rows": [[_NOW - 20 * _HOUR, 1, 1, 1, 1, 1], [_NOW - _HOUR, 3, 3, 3, 3, 1]]},
            id="hole-and-jump",
        ),
        pytest.param({"band": "1e40", "request_price": 1e-9}, id="wide-band"),
    ],
)
def test_hostile_inputs(changes, constants):
    _assert_shares(estimate_shares(replace(_BASE, **changes), constants))


@pytest.mark.parametrize("timeframe", TFS)
@pytest.mark.parametrize("pegged", [False, True])
def test_peer_still_increases_with_band(timeframe, pegged, cases, constants):
    ordinary = _request(cases[f"ordinary-{timeframe}-01"])
    rows = ordinary.rows
    if pegged:
        rows = [(row[0], 1, "1.0002", "0.9998", 1, row[5]) for row in rows]
    request = replace(ordinary, rows=rows, pegged=pegged, short_request=True)
    previous = 0.0
    for band in ("0", "0.00001", "0.001", "0.002", "0.0021", "0.005", "0.012", "0.0315", "1"):
        result = estimate_shares(replace(request, band=band), constants)
        assert result.K_used == 0
        assert ("PEGGED" in result.flags) == pegged
        assert result.p_still >= previous
        previous = result.p_still


def test_float_matches_shortest_decimal_text(cases, constants):
    ordinary = _request(cases["ordinary-15m-01"])
    rows = [(row[0], *(float(value) for value in row[1:])) for row in ordinary.rows]
    texts = [(row[0], *(repr(value) for value in row[1:])) for row in rows]
    band, price = 0.0021, 1.2345678901234567
    floating = replace(ordinary, rows=rows, band=band, request_price=price)
    textual = replace(ordinary, rows=texts, band=repr(band), request_price=repr(price))
    assert estimate_shares(floating, constants) == estimate_shares(textual, constants)


def test_exact_edges_and_own_span(constants):
    day = 24 * _HOUR
    rows = []
    first = _NOW // day - 204
    for place in range(first, first + 204):
        price = "1.00000000000000000000000000001"
        if place == first + 200:
            price = "1.100000000000000000000000000011"
        rows.append((place * day, price, price, price, price, 1))
    request = replace(
        _BASE,
        timeframe="1D",
        rows=rows,
        band=Decimal("0.1"),
        request_price=Decimal("1.100000000000000000000000000011"),
    )
    with localcontext(Context(prec=5)):
        result = estimate_shares(request, constants)
    assert result.start_price == Decimal("1.00000000000000000000000000001")
    assert result.still_low == Decimal("0.900000000000000000000000000009")
    assert result.still_high == Decimal("1.100000000000000000000000000011")
    assert result.move_since_close == 0.1
    assert result.K_used == result.T == 66
    oldest = next(place for place in range(first, first + 3) if place % 3 == 2)
    assert result.own_from_ms == (oldest + 1) * day
    assert result.own_to_ms == _NOW - (_NOW // day) % 3 * day


@pytest.mark.parametrize("override", [{"way": "CE0"}, {"way": "CH0"}, {"req": True}])
def test_rejects_unsupported_constants_even_on_another_timeframe(override, constants):
    tables = constants["timeframes"]
    modified = constants | {"timeframes": tables | {"1M": tables["1M"] | override}}
    with pytest.raises(ValueError, match="Unsupported"):
        estimate_shares(_BASE, modified)


def test_constants_hash_and_file_failures(tmp_path, monkeypatch):
    pinned_path = Path(shares_constants.__file__).with_suffix(".json")
    raw = pinned_path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SHARES_CONSTANTS_SHA256
    candidate = tmp_path / "constants.json"
    assert load_shares_constants(candidate) is None
    candidate.write_bytes(raw + b" ")
    assert load_shares_constants(candidate) is None
    broken = b"{broken"
    candidate.write_bytes(broken)
    assert load_shares_constants(candidate) is None
    monkeypatch.setattr(
        shares_constants, "SHARES_CONSTANTS_SHA256", hashlib.sha256(broken).hexdigest()
    )
    assert load_shares_constants(candidate) is None


def test_estimator_has_only_standard_library_imports_and_no_file_access():
    tree = ast.parse(inspect.getsource(shares_estimator))
    file_calls = {"open", "read_bytes", "read_text", "write_bytes", "write_text"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(name.name.split(".")[0] in sys.stdlib_module_names for name in node.names)
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module.split(".")[0] in sys.stdlib_module_names
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute)):
            name = node.func.id if isinstance(node.func, ast.Name) else node.func.attr
            assert name not in file_calls
