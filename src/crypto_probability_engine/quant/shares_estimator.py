"""Estimate the three shares for one timeframe using the PCT-1 constants."""

import math
from bisect import bisect_left, bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Context, Decimal, InvalidOperation, localcontext
from fractions import Fraction
from typing import NamedTuple

_Price = str | int | float | Decimal
ShareRow = tuple[int, _Price, _Price, _Price, _Price, _Price]

_DAY = 86_400_000
_HOUR = 3_600_000
_EPOCH = date(1970, 1, 1)
_BAR_MS = {"15m": 900_000, "1H": _HOUR, "4H": 4 * _HOUR, "1D": _DAY, "1W": 7 * _DAY}
_WINDOW = {"15m": 800, "1H": 800, "4H": 800, "1D": 204, "1W": 204, "1M": 28}
_HALT = {"15m": 96, "1H": 24, "4H": 6, "1D": 1, "1W": 1, "1M": 1}
_AHEAD = 6
_MIN_SIZE = 1e-9
_LOG_2 = math.log(2)
_DEFAULT_BAND = Decimal("0.002")
_GENERAL_BAND = Decimal("0.0021")
_PEG_LOW = Decimal("0.98")
_PEG_HIGH = Decimal("1.02")


@dataclass(frozen=True, slots=True)
class SharesInput:
    timeframe: str
    request_time_ms: int
    request_price: _Price | None
    band: str | float | Decimal
    venue: str
    pegged: bool
    short_request: bool
    rows: Sequence[ShareRow]
    finer: Mapping[str, Sequence[ShareRow]]


@dataclass(frozen=True, slots=True)
class SharesResult:
    p_up: float
    p_still: float
    p_down: float
    flags: tuple[str, ...]
    way: str
    rung: str
    size_from: str
    K_used: int
    K: int
    T: int
    D: int
    candles: int
    missing: int
    g: float
    expected_still: float
    delta: float | None
    size: float | None
    z: float | None
    band: float
    from_ms: int
    end_ms: int
    start_price: Decimal | None
    still_low: Decimal | None
    still_high: Decimal | None
    own_from_ms: int | None
    own_to_ms: int | None
    move_since_close: float | None
    shown_up: str
    shown_still: str
    shown_down: str


class _Candle(NamedTuple):
    high: float
    low: float
    close: Decimal
    close_float: float
    segment: int


class _Series(NamedTuple):
    candles: dict[int, _Candle]
    returns: dict[int, float]
    missing: int
    price_digits: int


class _Event(NamedTuple):
    anchor: int
    from_ms: int
    end_ms: int
    known_ms: int
    stale: bool


class _Size(NamedTuple):
    value: float
    rung: str
    source: str


class _Count(NamedTuple):
    used: int
    still: int
    apart: int
    expected: float
    oldest: int | None
    newest: int | None


_Curve = tuple[list[float], Sequence[float]]
_Values = tuple[Decimal, Decimal, Decimal, Decimal, Decimal]


def _number(value: object) -> Decimal | None:
    """Read an exact decimal as specified for input numbers in FORMAT."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        return None
    try:
        if isinstance(value, Decimal):
            number = value
        elif isinstance(value, float):
            number = Decimal(repr(value))
        else:
            number = Decimal(value)
    except (InvalidOperation, ValueError):
        return None
    if not number.is_finite() or (number and abs(number.adjusted()) > 40):
        return None
    return number if number else Decimal(0)


def _place(timeframe: str, ms: int) -> int:
    """Step 0 uses calendar months and Monday-based weeks."""
    if timeframe == "1M":
        day = _EPOCH + timedelta(days=ms // _DAY)
        return (day.year - 1970) * 12 + day.month - 1
    if timeframe == "1W":
        return (ms - 4 * _DAY) // _BAR_MS["1W"]
    return ms // _BAR_MS[timeframe]


def _opens(timeframe: str, place: int) -> int:
    """Return the boundary at which the previous candle closes (A28)."""
    if timeframe == "1M":
        month = date(1970 + place // 12, place % 12 + 1, 1)
        return (month - _EPOCH).days * _DAY
    offset = 4 * _DAY if timeframe == "1W" else 0
    return place * _BAR_MS[timeframe] + offset


def _row_values(row: Sequence[object]) -> _Values | None:
    """Convert the five numeric cells of a listed candle once (A23)."""
    opened, high, low, close, volume = (_number(value) for value in row[1:6])
    if opened is None or high is None or low is None or close is None or volume is None:
        return None
    return opened, high, low, close, volume


def _closed_window(
    rows: Sequence[ShareRow], timeframe: str, until_ms: int
) -> dict[int, _Values | None]:
    """Keep the last listed places, remembering conflicts and invalid rows (A6, A23)."""
    found: dict[int, _Values | None] = {}
    last_closed = _place(timeframe, until_ms) - 1
    for row in rows or ():
        if not isinstance(row, (tuple, list)) or len(row) < 6:
            continue
        opened = row[0]
        if type(opened) is not int or not 0 <= opened < 10**14:
            continue
        place = _place(timeframe, opened)
        if place > last_closed or _opens(timeframe, place) != opened:
            continue
        values = _row_values(row)
        if found.setdefault(place, values) != values:
            found[place] = None
    places = sorted(found)[-_WINDOW[timeframe] :]
    return {place: found[place] for place in places}


def _counting_candles(window: Mapping[int, _Values | None], timeframe: str) -> dict[int, _Values]:
    """Apply price checks and drop the candles from the 24th quiet hour (A23)."""
    valid = {}
    quiet = 0
    for place, values in window.items():
        if values is None:
            continue
        opened, high, low, close, volume = values
        if low <= 0 or not (low <= opened <= high and low <= close <= high) or volume < 0:
            continue
        quiet = quiet + 1 if volume == 0 else 0
        if quiet < _HALT[timeframe]:
            valid[place] = values
    return valid


def _series(rows: Sequence[ShareRow], timeframe: str, until_ms: int) -> _Series:
    """Build the window and its returns, breaking even across holes on a jump (A1)."""
    window = _closed_window(rows, timeframe, until_ms)
    valid = _counting_candles(window, timeframe)
    digits = max(
        (len(price.as_tuple().digits) for row in valid.values() for price in (row[0], row[3])),
        default=1,
    )
    candles: dict[int, _Candle] = {}
    returns: dict[int, float] = {}
    previous = None
    segment = 0
    with localcontext(Context(prec=digits + 1)):
        for place, (opened, high, low, close, _) in valid.items():
            close_float = float(close)
            if previous is not None:
                if opened * 2 > previous.close * 3 or opened * 3 < previous.close * 2:
                    segment += 1
                elif place - 1 in candles:
                    returns[place] = close_float / previous.close_float - 1
            previous = candles[place] = _Candle(
                float(high), float(low), close, close_float, segment
            )
    missing = next(reversed(window)) - next(iter(window)) + 1 - len(valid) if window else 0
    return _Series(candles, returns, missing, digits)


def _event(timeframe: str, now: int, own: _Series) -> _Event:
    """Step 0 starts at the last counted close and ends six bars later."""
    anchor = next(reversed(own.candles)) if own.candles else _place(timeframe, now) - 1
    start = _opens(timeframe, anchor + 1)
    end = _opens(timeframe, anchor + 1 + _AHEAD)
    stale = bool(own.candles) and 6 * (now - start) > end - start
    return _Event(anchor, start, end, start if own.candles else now, stale)


def _rung_e(returns: Mapping[int, float], forget: float) -> dict[int, float]:
    """Step 1 rung E forgets only when a neighbouring return exists (A4)."""
    sizes = {}
    variance = 0.0
    for place, change in returns.items():
        square = change**2
        variance = forget * variance + (1 - forget) * square if sizes else square
        sizes[place] = max(math.sqrt(variance * _AHEAD), _MIN_SIZE)
    return sizes


def _profile_cell(timeframe: str, place: int) -> int:
    """Step 1 reads the UTC profile by the future bar's open (A21)."""
    opened = _opens(timeframe, place)
    day = (opened // _DAY + 3) % 7
    hour = opened // _HOUR % 24
    if timeframe in ("15m", "1H"):
        return hour * 2 + (day >= 5)
    if timeframe == "4H":
        return (hour // 4) * 7 + day
    return day


def _rung_h(own: _Series, timeframe: str, anchor: int, fit: Mapping) -> float | None:
    """Step 1 rung H needs at least half of each active input's places (A19, A27)."""
    terms = [fit["beta_0"]]
    for name, weight in fit["inputs"].items():
        if weight["sd"] <= 0:
            continue
        if name == "M":
            profile = fit["profile"]
            cells = (_profile_cell(timeframe, anchor + i) for i in range(1, _AHEAD + 1))
            mean = math.fsum(profile[cell] for cell in cells) / _AHEAD
        else:
            kind, length = name.split("_")
            length = int(length)
            places = range(anchor - length + 1, anchor + 1)
            if kind == "RV":
                values = [own.returns[i] * own.returns[i] for i in places if i in own.returns]
            else:
                candles = (own.candles[i] for i in places if i in own.candles)
                values = [math.log(c.high / c.low) ** 2 / (4 * _LOG_2) for c in candles]
            if 2 * len(values) < length:
                return None
            mean = math.fsum(values) / len(values)
        scaled = (math.log(mean + 1e-10) - weight["mean"]) / weight["sd"]
        terms.append(weight["beta"] * scaled)
    ln_variance = min(max(math.fsum(terms), -60.0), 20.0)
    return max(math.sqrt(math.exp(ln_variance)), _MIN_SIZE)


def _current_size(
    request: SharesInput, const: Mapping, own: _Series, event: _Event, today_e: float
) -> _Size:
    """Step 1 takes an own size, a finer size, or the listing prior."""
    if len(own.returns) >= 30:
        if const["way"] == "CH":
            value = _rung_h(own, request.timeframe, event.anchor, const["H"])
            if value is not None:
                return _Size(value, "H", "OWN")
        return _Size(today_e, "E", "OWN")

    for finer in ("4H", "1H", "15m"):
        if finer not in const["kappa"]:
            continue
        lender = _series((request.finer or {}).get(finer, ()), finer, event.known_ms)
        if len(lender.returns) >= 30:
            sizes = _rung_e(lender.returns, const["lambda"])
            value = sizes[next(reversed(sizes))]
            scale = math.sqrt((event.end_ms - event.from_ms) / (_AHEAD * _BAR_MS[finer]))
            return _Size(
                max(value * scale * const["kappa"][finer], _MIN_SIZE), "E", f"FINER:{finer}"
            )
    return _Size(max(const["s_new"], _MIN_SIZE), "E", "LISTING_PRIOR")


def _expit(logit: float) -> float:
    """Step 2 converts log odds to a share without overflow."""
    if logit >= 0:
        return 1 / (1 + math.exp(-logit))
    odds = math.exp(logit)
    return odds / (1 + odds)


def _between(xs: Sequence[float], ys: Sequence[float], x: float) -> float:
    """Step 2 interpolates between the two knots around the input (A24)."""
    right = bisect_left(xs, x, lo=1)
    left = right - 1
    return ys[left] + (ys[right] - ys[left]) * (x - xs[left]) / (xs[right] - xs[left])


def _curve_knots(table: Mapping) -> _Curve:
    """Step 2 stores curve knots in log band-to-size units (A24)."""
    return [j / 4 * _LOG_2 for j in table["j"]], table["logit"]


def _curve_logit(curve: _Curve, z: float) -> tuple[float, bool]:
    """Step 2 evaluates the curve, continuing its slope beyond the ends (A24)."""
    xs, ys = curve
    if z == 0:
        return -math.inf, True
    x = math.log(z)
    if len(xs) == 1:
        return ys[0] + 0.5 * (x - xs[0]), x != xs[0]
    if xs[0] <= x <= xs[-1]:
        return _between(xs, ys, x), False
    edge, adjacent = (0, 1) if x < xs[0] else (-1, -2)
    slope = (ys[edge] - ys[adjacent]) / (xs[edge] - xs[adjacent])
    return ys[edge] + min(max(slope, 0.5), 3.0) * (x - xs[edge]), True


def _flat_peer(table: Mapping, band: float, pegged: bool) -> tuple[float, bool]:
    """Step 2 reads the applicable flat table, holding its end values (A24)."""
    knots = table["knots"]
    shares = table["pegged" if pegged else "ordinary"]
    if band < knots[0]:
        return shares[0], True
    if band > knots[-1]:
        return shares[-1], True
    return _between(knots, shares, band), False


def _band_factors(band: Decimal) -> tuple[Decimal, Decimal, int]:
    """Keep enough digits for exact inclusive band edges (D2)."""
    precision = max(len(band.as_tuple().digits), 1 - band.as_tuple().exponent, band.adjusted() + 1)
    with localcontext(Context(prec=precision + 1)):
        return 1 - band, 1 + band, precision + 1


def _own_count(
    own: _Series,
    timeframe: str,
    factors: tuple[Decimal, Decimal, int],
    band: float,
    limit: int,
    peer: float,
    sizes_e: Mapping[int, float],
    curve_e: _Curve | None,
) -> _Count:
    """Step 3 counts eligible six-bar outcomes, starting with the newest."""
    still = apart = 0
    oldest = newest = last_apart = None
    expected = []
    first_factor, last_factor, precision = factors
    phase = 0 if timeframe == "1W" else 2
    sized_places = list(sizes_e)
    first_sized = 0
    if curve_e is not None:
        if len(sizes_e) < 24:
            return _Count(0, 0, 0, 0.0, None, None)
        first_sized = sized_places[23]

    with localcontext(Context(prec=own.price_digits + precision)):
        for place in reversed(own.candles):
            if len(expected) == limit or (curve_e is not None and place < first_sized):
                break
            end = own.candles.get(place + _AHEAD)
            if place % 3 != phase or end is None:
                continue
            start = own.candles[place]
            if start.segment != end.segment:
                continue
            g = peer
            if curve_e is not None:
                last_return = sized_places[bisect_right(sized_places, place) - 1]
                g = _expit(_curve_logit(curve_e, band / sizes_e[last_return])[0])
            expected.append(g)
            still += start.close * first_factor <= end.close <= start.close * last_factor
            if newest is None:
                newest = place
            oldest = place
            if last_apart is None or last_apart - place >= _AHEAD:
                last_apart = place
                apart += 1
    return _Count(len(expected), still, apart, math.fsum(expected), oldest, newest)


def _join(const: Mapping, logit: float, count: _Count) -> tuple[float, float | None]:
    """Step 4 joins with the own count and clips the still share."""
    used, still, _, expected, _, _ = count
    delta: float | None = 0.0
    if used and const["way"] == "N":
        least = 0.5 / (used + 1)
        share = least if still == 0 else 1 - least if still == used else still / used
        delta = None
    else:
        if used:
            k = const["k"]
            delta = math.log((still + k) / (expected + k)) - math.log(
                (used - still + k) / (used - expected + k)
            )
        share = _expit(logit + delta)
    return min(max(share, 0.0005), 0.9995), delta


def _shown(still: float) -> tuple[str, str]:
    """Step 6 rounds the middle toward 50 at a tie and splits the rest."""
    with localcontext(Context()):
        percent = Decimal(repr(still)) * 100
        step = Decimal(1)
        if not 2 <= percent <= 98:
            step = (
                Decimal("0.2") if Decimal("0.2") <= percent <= Decimal("99.8") else Decimal("0.02")
            )
        middle = (percent // step) * step
        twice_remainder = 2 * (percent - middle)
        if twice_remainder > step or (twice_remainder == step and percent < 50):
            middle += step
        side = (100 - middle) / 2
        return f"{side.normalize():f}%", f"{middle.normalize():f}%"


def _is_general(request: SharesInput, now: int, price: Decimal | None, own: _Series) -> bool:
    """Use the general table only when no request price or closed price exists (A16)."""
    if price is not None or own.candles:
        return False
    return not any(
        _series(rows, timeframe, now).candles
        for timeframe, rows in (request.finer or {}).items()
        if timeframe in _WINDOW
    )


def estimate_shares(request: SharesInput, constants: Mapping) -> SharesResult:
    """Return the three shares and their basis for a single request."""
    tables = constants["timeframes"]
    if any(
        table["way"] not in {"P", "N", "S", "CE", "CH"} or table.get("req")
        for table in tables.values()
    ):
        raise ValueError("Unsupported shares constants way or REQ variant")

    timeframe = request.timeframe
    const = tables[timeframe]
    way = const["way"]
    now = request.request_time_ms
    if type(now) is not int or not -60_000_000_000_000 <= now < 250_000_000_000_000:
        now = 0
    price = _number(request.request_price)
    if price is not None and price <= 0:
        price = None
    own = _series(request.rows, timeframe, now)
    event = _event(timeframe, now, own)
    general = _is_general(request, now, price, own)
    band = _number(request.band)
    if general:
        band = _GENERAL_BAND
    elif band is None or band < 0:
        band = _DEFAULT_BAND
    band_float = float(band)
    factors = _band_factors(band)
    depeg = request.pegged and any(
        not _PEG_LOW <= own.candles[i].close <= _PEG_HIGH for i in list(own.candles)[-_AHEAD:]
    )
    pegged = request.pegged and not depeg

    size = None
    z = curve_e = None
    sizes_e = {}
    if way in ("CE", "CH") and not general:
        sizes_e = _rung_e(own.returns, const["lambda"])
        today_e = 0.0
        if sizes_e:
            today_e = sizes_e[next(reversed(sizes_e))]
            if way == "CH" and const["lambda_fallback"] != const["lambda"]:
                fallback = _rung_e(own.returns, const["lambda_fallback"])
                today_e = fallback[next(reversed(fallback))]
        size = _current_size(request, const, own, event, today_e)
        curve_e = _curve_knots(const["GE"])
        today_curve = _curve_knots(const["GH"]) if size.rung == "H" else curve_e
        z = band_float / size.value
        logit, outside = _curve_logit(today_curve, z)
        peer = _expit(logit)
    else:
        peer, outside = _flat_peer(const["B"], band_float, pegged)
        logit = math.log(peer / (1 - peer))

    candles = len(own.candles)
    young = candles < (24 if timeframe == "1M" else 200)
    most = 0 if way == "P" else const["K"]
    limit = most if not (young or request.short_request) else 0
    count = _own_count(own, timeframe, factors, band_float, limit, peer, sizes_e, curve_e)
    still, delta = _join(const, logit, count)
    side = (1 - still) / 2
    flags = (
        ("YOUNG", young and not request.short_request and not general),
        ("GAPS", own.missing > 0),
        ("SHORT_REQUEST", request.short_request),
        ("STALE", event.stale),
        ("OTHER_VENUE", request.venue != "BINANCE"),
        ("EXTRAPOLATED", outside and delta is not None),
        ("PEGGED", pegged),
        ("DEPEG", depeg),
        ("GENERAL", general),
    )

    last = own.candles.get(event.anchor)
    start = last.close if last else None
    low = high = None
    if start is not None:
        with localcontext(Context(prec=own.price_digits + factors[2])):
            low, high = start * factors[0], start * factors[1]
    move = float(Fraction(price) / Fraction(start) - 1) if price and start else None
    own_from = _opens(timeframe, count.oldest + 1) if count.oldest is not None else None
    own_to = _opens(timeframe, count.newest + _AHEAD + 1) if count.newest is not None else None
    shown_side, shown_still = _shown(still)
    return SharesResult(
        p_up=side,
        p_still=still,
        p_down=side,
        flags=tuple(name for name, present in flags if present),
        way=way,
        rung=size.rung if size else "FLAT",
        size_from=size.source if size else "NONE",
        K_used=count.used,
        K=min(most, 58) if timeframe == "1D" and size else most,
        T=count.still,
        D=count.apart,
        candles=candles,
        missing=own.missing,
        g=peer,
        expected_still=count.expected,
        delta=delta,
        size=size.value if size else None,
        z=z,
        band=band_float,
        from_ms=event.from_ms,
        end_ms=event.end_ms,
        start_price=start,
        still_low=low,
        still_high=high,
        own_from_ms=own_from,
        own_to_ms=own_to,
        move_since_close=move,
        shown_up=shown_side,
        shown_still=shown_still,
        shown_down=shown_side,
    )
