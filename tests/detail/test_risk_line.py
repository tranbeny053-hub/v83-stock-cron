"""The loss line is a display of the frozen distribution, with independent scale checks."""

from __future__ import annotations

import json
import math
import os
import re
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import TypeAdapter, ValidationError

from crypto_probability_engine.api.schemas import RiskLine
from crypto_probability_engine.detail import risk_line
from crypto_probability_engine.quant.probability_distributional import (
    _SCALE_FLOOR,
    FROZEN_B3_PARAMETERS,
)
from tests.fixtures.market_data import make_candles, make_downtrend_snapshot, make_snapshot

ROOT = Path(__file__).resolve().parents[2]
TITLE = "24 giờ tới có thể mất bao nhiêu?"
LINES = {
    "EPISTEMIC_NOT_ALLOW": "Không có số: lúc này chưa đủ dữ liệu tin cậy cho coin này.",
    "NOT_LIVE_DATA": "Không có số: lần phân tích này không dùng giá thật.",
    "VENUE_NOT_BINANCE": (
        "Không có số: mức này chỉ tính được từ giá Binance, và lần này Binance không cung cấp giá."
    ),
    "PEGGED_COIN": (
        "Không có số: coin này bám, hoặc có vẻ bám, theo giá của một thứ khác. "
        "Quá khứ êm ả của nó sẽ che mất rủi ro thật."
    ),
    "IMPLAUSIBLE_SCALE": "Không có số: biến động giá gần đây không cho ra ước tính dùng được.",
}


def build(snapshot=None, *, base="BTC", action="ALLOW", live=True):
    return risk_line.build_risk_line(
        snapshot=snapshot or make_snapshot(provider="binance"),
        base_asset=base,
        epistemic_action=action,
        is_live_data=live,
    )


def test_frozen_quantile_and_no_copied_coefficient():
    table = FROZEN_B3_PARAMETERS["4H"]["table"]
    assert table[5][1] == 0.05
    assert table[5][0] < 0
    src = ROOT / "src"
    original = src / "crypto_probability_engine/quant/probability_distributional.py"
    excluded = re.compile(r"5a|f3|look_run|holdout|sealed|f2_", re.I)
    for directory, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d != "__pycache__" and not excluded.search(d)]
        for name in files:
            path = Path(directory) / name
            if path != original and not excluded.search(name):
                assert b"1.6029198244" not in path.read_bytes(), path


@pytest.mark.parametrize(
    "factory,loss,percent",
    [
        (make_snapshot, 0.003520719243272474, "0.4"),
        (make_downtrend_snapshot, 0.004943282671301345, "0.5"),
    ],
)
def test_numeric_fields_match_634a3a48(factory, loss, percent):
    block = build(factory(provider="binance"))
    assert block["loss_frac"] == pytest.approx(loss, rel=1e-12, abs=0)
    assert block["loss_pct_1dp"] == percent
    assert block["display"]["figure"] == percent.replace(".", ",") + "%"


def test_independent_ewma_of_simple_returns():
    snapshot = make_downtrend_snapshot(provider="binance")
    closes = [c.close for c in snapshot.candles]
    returns = [b / a - 1 for a, b in zip(closes[:-1], closes[1:], strict=True)]
    variance = returns[0] ** 2
    for change in returns[1:]:
        variance = 0.99 * variance + 0.01 * change**2
    expected = 1.6029198244 * math.sqrt(6) * math.sqrt(variance)
    block = build(snapshot)
    assert block["loss_frac"] == pytest.approx(expected, rel=1e-12, abs=0)
    assert block["loss_pct_1dp"] == f"{100 * expected:.1f}"


@pytest.mark.parametrize(
    ("hour", "when"),
    [(8, "15:00 ngày 5/1"), (0, "07:00 ngày 5/1"), (20, "03:00 ngày 6/1")],
)
def test_available_display_uses_last_close_even_across_midnight(hour, when):
    anchor = datetime(2026, 1, 5, hour, tzinfo=UTC)
    snapshot = replace(make_snapshot(provider="binance"), candles=make_candles(as_of_utc=anchor))
    block = build(snapshot)
    assert block["anchor_close_utc"] == f"2026-01-05T{hour:02d}:00:00Z"
    assert block["display"] == {
        "title": TITLE,
        "figure": "0,4%",
        "line": (
            "Ước tính cứ 20 ngày thì khoảng 1 ngày, giá sau 24 giờ giảm hơn 0,4% "
            f"so với giá đóng nến 4H gần nhất ({when}, giờ Việt Nam)."
        ),
        "caveat_line": (
            "Vào ngày xấu nhất, mức lỗ có thể lớn gấp nhiều lần. Trong ngày, giá có thể "
            "xuống dưới mức này rồi lên lại. Kém tin cậy hơn với coin mới niêm yết. Chưa gồm phí."
        ),
        "honesty_line": (
            "Không phải mức lỗ tối đa. Không phải điểm cắt lỗ. Không phải bảo đảm. "
            "Không cho biết giá sẽ lên hay xuống."
        ),
        "validation_line": "Not validated by UCPE (UCPE chưa kiểm chứng).",
    }


@pytest.mark.parametrize(
    ("action", "live", "provider", "base", "reason"),
    [
        (None, False, "okx", "USDC", "EPISTEMIC_NOT_ALLOW"),
        ("ABORT", True, "binance", "BTC", "EPISTEMIC_NOT_ALLOW"),
        ("ALLOW", False, "okx", "USDC", "NOT_LIVE_DATA"),
        ("ALLOW", 1, "binance", "BTC", "NOT_LIVE_DATA"),
        ("ALLOW", True, "okx", "USDC", "VENUE_NOT_BINANCE"),
        ("ALLOW", True, "binance", "usdc", "PEGGED_COIN"),
        ("ALLOW", True, "binance", "BTC", "IMPLAUSIBLE_SCALE"),
    ],
)
def test_first_refusal_wins_and_exposes_no_estimate(action, live, provider, base, reason):
    snapshot = replace(make_snapshot(provider=provider), candles=())
    block = build(snapshot, base=base, live=live, action=action)
    assert block == {
        "schema": "risk-line.v1",
        "status": "UNAVAILABLE",
        "reason": reason,
        "timeframe": "4H",
        "horizon_hours": 24,
        "quantile_p": 0.05,
        "validated": False,
        "anchor_close_utc": None,
        "loss_frac": None,
        "loss_pct_1dp": None,
        "display": {"title": TITLE, "line": LINES[reason]},
    }


@pytest.mark.parametrize("base", "BTC eth arb BB BNB CKB DGB SHIB TRB YB".split())
def test_ordinary_assets(base):
    assert build(base=base)["status"] == "AVAILABLE"


@pytest.mark.parametrize(
    "base",
    "usdc FDUSD TUSD USDP DAI BUSD USD1 USDE PYUSD RLUSD XUSD BFUSD USDS USDD EUR EURI AEUR "
    "GBP AUD TRY BRL KGST PAXG XAUT BNSOL SUSD GUSD USDG U RWUSD WBTC WBETH BETH BBTC BTCB "
    "CBBTC TBTC STETH WSTETH CBETH RETH XXXB newb".split(),
)
def test_refused_assets(base):
    assert build(base=base)["reason"] == "PEGGED_COIN"


@pytest.mark.parametrize(
    ("last", "reason"),
    [
        (102.0, None),
        (101.99999, "PEGGED_COIN"),
        (0, "IMPLAUSIBLE_SCALE"),
        (-1, "IMPLAUSIBLE_SCALE"),
    ],
)
def test_close_range_boundary(last, reason):
    snapshot = make_snapshot(provider="binance")
    closes = [100.0] * (len(snapshot.candles) - 1) + [last]
    candles = tuple(replace(c, close=p) for c, p in zip(snapshot.candles, closes, strict=True))
    assert build(replace(snapshot, candles=candles))["reason"] == reason


@pytest.mark.parametrize(
    "scale",
    [
        math.nan,
        math.inf,
        -1,
        0,
        _SCALE_FLOOR,
        _SCALE_FLOOR / 2,
        0.0001,  # Nonzero but rounds to 0.0%.
        0.9999 / 1.6029198244,  # Below one but rounds to 100.0%.
        1.0,
        1.5e308,
        ValueError(),
        OverflowError(),
    ],
)
def test_implausible_scales(monkeypatch, scale):
    def compute(*args, **kwargs):
        if isinstance(scale, Exception):
            raise scale
        return SimpleNamespace(sigma_h=scale)

    monkeypatch.setattr(risk_line, "compute_distributional_probabilities", compute)
    assert build()["reason"] == "IMPLAUSIBLE_SCALE"


def test_both_validators_agree_on_the_wire_contract():
    schema = json.loads((ROOT / "schemas/response.schema.json").read_text())
    validator = Draft202012Validator(
        schema["properties"]["risk_line"], format_checker=FormatChecker()
    )
    model = TypeAdapter(RiskLine | None)
    available = build()
    unavailable = build(live=False)
    display = available["display"]
    short = unavailable["display"]
    cases = [
        (None, True),
        (available, True),
        (unavailable, True),
        ({**available, "extra": 0}, False),
        ({k: v for k, v in available.items() if k != "reason"}, False),
        ({**available, "display": short}, False),
        ({**available, "display": {k: v for k, v in display.items() if k != "figure"}}, False),
        ({**available, "display": {**display, "figure": "0.4%"}}, False),
        ({**unavailable, "display": {**short, "figure": "0,4%"}}, False),
        ({**available, "display": {**display, "price": 10}}, False),
        ({**available, "display": {**display, "line": 1}}, False),
        ({**unavailable, "display": {**short, "caveat_line": "extra"}}, False),
        ({**unavailable, "display": {**short, "honesty_line": "extra"}}, False),
        ({**unavailable, "display": {**short, "validation_line": "extra"}}, False),
        (
            {
                **available,
                "display": {k: v for k, v in display.items() if k != "validation_line"},
            },
            False,
        ),
        ({**unavailable, "price": 10}, False),
        ({**unavailable, "reason": None}, False),
        ({**unavailable, "reason": "UNKNOWN"}, False),
        ({**available, "reason": "PEGGED_COIN"}, False),
        ({**available, "anchor_close_utc": "yesterday"}, False),
        ({**available, "anchor_close_utc": "2026-13-40T99:99:99Z"}, False),
        ({**available, "anchor_close_utc": "2026-01-05T08:00:00+07:00"}, False),
        ({**available, "anchor_close_utc": "2026-01-05T08:00:00z"}, False),
        ({**available, "anchor_close_utc": "２０２６-01-05T08:00:00Z"}, False),
        ({**available, "loss_pct_1dp": "1.23"}, False),
        ({**available, "loss_pct_1dp": "1.２"}, False),
        ({**available, "loss_pct_1dp": 1.2}, False),
    ]
    for key, bad in (
        ("schema", "other"),
        ("timeframe", "1H"),
        ("horizon_hours", 6),
        ("quantile_p", 0.5),
        ("validated", True),
        ("validated", 0),
        ("status", "UNKNOWN"),
    ):
        cases.append(({**available, key: bad}, False))
    for key in ("anchor_close_utc", "loss_frac", "loss_pct_1dp"):
        cases.append(({**available, key: None}, False))
        cases.append(({**unavailable, key: available[key]}, False))
    for loss in (0, 1, -0.1, math.nan, math.inf, -math.inf, "0.1", True):
        cases.append(({**available, "loss_frac": loss}, False))
    for block, expected in cases:
        assert validator.is_valid(block) is expected, block
        try:
            model.validate_python(block)
        except ValidationError:
            assert not expected, block
        else:
            assert expected, block


def test_only_the_model_refuses_a_day_its_month_lacks():
    """The one documented difference: a JSON pattern cannot know the length of a month."""
    schema = json.loads((ROOT / "schemas/response.schema.json").read_text())
    validator = Draft202012Validator(schema["properties"]["risk_line"])
    for day in ("2026-02-31", "2026-04-31", "2027-02-29"):
        block = {**build(), "anchor_close_utc": f"{day}T08:00:00Z"}
        assert validator.is_valid(block)
        with pytest.raises(ValidationError):
            RiskLine.model_validate(block)
