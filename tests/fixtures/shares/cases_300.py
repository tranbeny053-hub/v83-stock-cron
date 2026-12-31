"""Fixed-seed cases for the three UCPE shares, including the 71 reference demos.

The digest of each generated case is pinned in expected.json.
"""

import hashlib
import json
import random

from tests.fixtures.shares import make_cases as mk

TFS = ("15m", "1H", "4H", "1D", "1W", "1M")
FINER = {
    "15m": (),
    "1H": ("15m",),
    "4H": ("1H", "15m"),
    "1D": ("4H", "1H", "15m"),
    "1W": ("4H", "1H", "15m"),
    "1M": ("4H", "1H", "15m"),
}
SECONDS = {"15m": 900, "1H": 3600, "4H": 14400, "1D": 86400, "1W": 604800, "1M": 2592000}
PRICES = (
    (0.00001234, 8),
    (0.000341, 8),
    (0.01207, 6),
    (0.6512, 4),
    (3.1077, 4),
    (42.31, 3),
    (187.6, 2),
    (1204.5, 2),
)
SPREADS = ("0.002", "0.00205", "0.0021", "0.0021", "0.0021", "0.00225", "0.0025", "0.003")
START = mk.utc("2025-01-01T00:00")


def moment(rng, tf, share=None):
    """A request some way into the candle after a close: by default within its first eighth."""
    opened = mk.period(tf, START + mk.timedelta(seconds=rng.randrange(0, 545 * 86400)))
    end = mk.shift(tf, opened, 1)
    share = rng.uniform(0.001, 0.12) if share is None else share
    return opened + mk.timedelta(seconds=round((end - opened).total_seconds() * share))


def coin(rng, tf, at, count, price, decimals, sigma=1.0, avoid=0.0, still=None):
    """(candles of the timeframe, daily candles) of a coin with `count` closed candles. `still`:
    a price that hardly moves.
    """
    last = mk.last_closed(tf, at)
    if tf not in ("1W", "1M"):
        if still:
            return mk.steady(rng, tf, last, count, price, still, decimals), []
        return mk.walk(rng, tf, last, count, price, mk.SIGMA[tf] * sigma, decimals, avoid), []
    today = mk.last_closed("1D", at)
    days = (today - mk.shift(tf, last, 1 - count)).days + 1
    rows = (
        mk.steady(rng, "1D", today, days, price, still, decimals)
        if still
        else mk.walk(rng, "1D", today, days, price, mk.SIGMA["1D"] * sigma, decimals)
    )
    return mk.closed(mk.merge(rows, tf), tf, at), mk.days_for(rows, tf, at)


def cell(name, what, tf, at, candles, daily=(), decimals=4, **other):
    case = mk.cell(name, what, "run", tf, at, candles, daily=list(daily), **other)
    if candles and "request_price" not in other:
        case["request_price"] = f"{float(candles[-1][4]) * 1.0013:.{decimals}f}"
    return case


def ordinary(tf):
    for i in range(20):
        name = f"ordinary-{tf}-{i + 1:02d}"
        rng = mk.rng_of(name)
        price, decimals = PRICES[i % len(PRICES)]
        fewest = {"1D": 200, "1W": 200, "1M": 25}.get(tf, 207)
        count = mk.WINDOW[tf] if i < 14 else rng.randrange(fewest, mk.WINDOW[tf])
        at = moment(rng, tf)
        sigma = (0.4, 0.7, 1.0, 1.0, 1.5, 2.2)[i % 6]
        rows, daily = coin(rng, tf, at, count, price, decimals, sigma)
        yield cell(
            name,
            f"ordinary: {count} candles, moves {sigma} times the usual",
            tf,
            at,
            rows,
            daily,
            decimals,
            band=SPREADS[i % len(SPREADS)],
        )


def missing(tf):
    for i in range(5):
        name = f"missing-{tf}-{i + 1}"
        rng = mk.rng_of(name)
        at, n = moment(rng, tf), mk.WINDOW[tf]
        holes = {0: 3, 1: 12, 2: 25, 3: 2, 4: 8}[i] if n > 100 else (1, 2, 3, 1, 2)[i]
        rows, daily = coin(rng, tf, at, n + (holes if tf not in ("1W", "1M") else 0), 27.0, 4, 1.0)
        if i == 3:
            gone, what = [-2] + ([-4] if holes > 1 else []), "the candle before the last is missing"
        elif i == 4 and n > 100:
            first = rng.randrange(len(rows) // 2, len(rows) - 30)
            gone, what = (
                list(range(first, first + holes)),
                f"{holes} candles in a row are missing, and behind them "
                "the price stands 60% lower: a break",
            )
            rows = rows[:first] + [mk.scaled(candle, 0.4) for candle in rows[first:]]
        else:
            gone, what = rng.sample(range(2, len(rows) - 1), holes), f"{holes} candles missing"
        if daily:
            daily = mk.without(daily, rng.sample(range(2, len(daily) - 1), 5 + 3 * i))
            what += f"; {5 + 3 * i} days missing behind the size"
        yield cell(name, what, tf, at, mk.without(rows, gone), daily)


def young(tf, much):
    """Counts around the borders: 1, 7 (first outcome), 29 to 31 (own size), 54 (first anchor on
    the curve), the last one without an own count.
    """
    counts = {
        "15m": (1, 12, 30, 31, 90, 199),
        "1H": (1, 7, 30, 31, 60, 110, 199),
        "4H": (1, 7, 30, 31, 54, 120, 199),
        "1D": (1, 5, 29, 31, 60, 120, 199),
        "1W": (0, 1, 3, 5, 12, 60, 199),
        "1M": (0, 1, 2, 5, 12, 23),
    }[tf][:much]
    for i, count in enumerate(counts):
        name = f"young-{tf}-{i + 1}"
        rng = mk.rng_of(name)
        at = moment(rng, tf)
        price, decimals = PRICES[(i + 2) % len(PRICES)]
        if (
            count * SECONDS[tf] <= 45 * 86400
        ):  # finer candles at hand: one path of 15-minute candles since the listing
            listing = mk.shift(tf, mk.period(tf, at), -count) + (
                mk.STEP["15m"] * rng.randrange(1, 15 if tf == "4H" else 40)
                if tf in ("4H", "1D", "1W", "1M")
                else mk.timedelta(0)
            )
            if count == 0:
                listing = at - mk.STEP["15m"] * (170 if tf == "1W" else 90)
                if listing < mk.period(tf, at):
                    listing = mk.period(tf, at) + mk.STEP["15m"]
                    at = listing + mk.STEP["15m"] * 170
            frames = (tf, *FINER[tf], *(("1D",) if tf in ("1W", "1M") else ()))
            all_of = mk.listed_on(
                rng, listing, at, PRICES[3 + i % 5][0], frames
            )  # its candles have four decimals
            rows = all_of.pop(tf)
            daily = all_of.pop("1D", []) if tf in ("1W", "1M") else []
            if tf in ("1W", "1M") and rows:
                daily = [day for day in daily if day[0] < mk.ms(mk.period(tf, at))]
            some = next(rows_ for rows_ in (rows, daily, *all_of.values()) if rows_)
            yield cell(
                name,
                f"young: {len(rows)} candles, finer ones at hand",
                tf,
                at,
                rows,
                daily,
                4,
                finer=all_of,
                request_price=some[-1][4],
            )
        else:
            rows, daily = coin(rng, tf, at, count, price, decimals, 1.4)
            yield cell(
                name,
                f"young: {len(rows)} candles, nothing finer at hand",
                tf,
                at,
                rows,
                daily,
                decimals,
            )


def pegged(tf, much):
    for i in range(much):
        name = f"pegged-{tf}-{i + 1}"
        rng = mk.rng_of(name)
        at = moment(rng, tf)
        rows, daily = coin(
            rng, tf, at, mk.WINDOW[tf], 1.0, 4, still=(0.0002, 0.0007, 0.0002, 0.0004)[i]
        )
        what = "a dollar token near its peg"
        if i == 1:  # a close more than 2% off among the last six that count
            back = rng.randrange(1, 7)
            off = f"{rng.uniform(0.90, 0.975):.4f}"
            low = f"{float(off) - 0.004:.4f}"
            rows[-back] = [rows[-back][0], rows[-back][1], rows[-back][2], low, off, rows[-back][5]]
            what = f"a dollar token, {back} closes ago more than 2% off the peg: depeg"
        if i == 2:
            rows[-7] = [rows[-7][0], rows[-7][1], rows[-7][2], "0.9401", "0.9500", rows[-7][5]]
            what = "a dollar token, off the peg seven closes ago: six closes are back, pegged again"
        yield cell(name, what, tf, at, rows, daily, listed_pegged=True)


def none_still(tf, i):
    name = f"none-{tf}-{i + 1}"
    rng = mk.rng_of(name)
    at = moment(rng, tf)
    band = SPREADS[i % len(SPREADS)]
    price, decimals = PRICES[i % len(PRICES)]
    if tf in ("1W", "1M"):
        for turn in range(
            400
        ):  # moves of weeks and months come from days: draw until none is still
            rng = random.Random(f"{mk.SEED}:{name}:{turn}")
            rows, daily = coin(rng, tf, at, mk.WINDOW[tf], price, decimals, 1.6)
            if all(
                abs(float(b[4]) / float(a[4]) - 1) > 0.004
                for a, b in zip(rows, rows[6:], strict=False)
            ):
                break
    else:
        rows, daily = coin(rng, tf, at, mk.WINDOW[tf], price, decimals, 1.5, avoid=0.0045)
    return cell(
        name,
        "T = 0: no outcome of the coin ended inside the band",
        tf,
        at,
        rows,
        daily,
        decimals,
        band=band,
    )


def all_still(tf, i):
    name = f"all-{tf}-{i + 1}"
    rng = mk.rng_of(name)
    at = moment(rng, tf)
    price, decimals = ((1.0862, 4), (0.05121, 6), (14.72, 4), (1.0, 4))[i % 4]
    rows, daily = coin(
        rng,
        tf,
        at,
        mk.WINDOW[tf],
        price,
        decimals,
        still=(0.00012, 0.00006, 0.0002, 0.00015)[i % 4],
    )
    return cell(
        name,
        "T = K': every outcome of the coin ended inside the band",
        tf,
        at,
        rows,
        daily,
        decimals,
    )


def between(tf, much):
    for i in range(much):
        name = f"between-{tf}-{i + 1}"
        rng = mk.rng_of(name)
        share = (0.25, 0.5, 0.75, 0.97)[i]
        at = moment(rng, tf, share)
        rows, daily = coin(rng, tf, at, mk.WINDOW[tf], 118.0, 2)
        move = rng.gauss(0, 0.02)
        yield cell(
            name,
            f"asked for at {share:.0%} of the candle after the last close; "
            f"the price has moved {move:+.1%}",
            tf,
            at,
            rows,
            daily,
            2,
            request_price=f"{float(rows[-1][4]) * (1 + move):.2f}",
        )


def ends(ways):
    """20 cases at the ends of the tables: bands on and beyond the knots, sizes that lead beyond
    both ends of the curve, a price that never moves, no usable band.
    """
    bands = ("0", "0.0019", "0.02", "0.0315", "nan")
    k = 0
    for tf in TFS:
        for i in range(4 if tf in ("15m", "4H") else 3):
            k += 1
            name = f"ends-{tf}-{i + 1}"
            rng = mk.rng_of(name)
            at = moment(rng, tf)
            if ways[tf][0] == "C" and i < 2:
                calm = i == 0
                rows, daily = coin(
                    rng,
                    tf,
                    at,
                    mk.WINDOW[tf],
                    0.8,
                    6,
                    12.0 if not calm else 1.0,
                    still=0.000001 if calm else None,
                )
                yield cell(
                    name,
                    "a price that hardly moves: beyond the curve's upper end"
                    if calm
                    else "a very wild coin: towards the curve's lower end",
                    tf,
                    at,
                    rows,
                    daily,
                    6,
                )
            else:
                band = bands[(k + i) % len(bands)]
                rows, daily = coin(rng, tf, at, mk.WINDOW[tf], 7.0, 4)
                yield cell(name, f"band {band}", tf, at, rows, daily, band=band)


def all_cases(constants):
    """The 371 cases in a fixed order. They depend on the constants only through the ways (which
    timeframe reads an own count, which has a curve).
    """
    ways = {tf: constants["timeframes"][tf]["way"] for tf in TFS}
    reads = [tf for tf in TFS if ways[tf] in ("N", "S", "CE", "CH")]
    assert reads, "no way reads an own count: T = 0 and T = K' do not exist here"
    cases = [case for tf in TFS for case in ordinary(tf)] + [
        case for tf in TFS for case in missing(tf)
    ]
    cases += [
        case for tf, much in zip(TFS, (6, 7, 7, 7, 7, 6), strict=True) for case in young(tf, much)
    ]
    cases += [
        case for tf, much in zip(TFS, (3, 4, 4, 4, 3, 2), strict=True) for case in pegged(tf, much)
    ]
    cases += [none_still(reads[i % len(reads)], i // len(reads)) for i in range(30)] + [
        all_still(reads[i % len(reads)], i // len(reads)) for i in range(20)
    ]
    cases += [
        case for tf, much in zip(TFS, (3, 4, 4, 4, 3, 2), strict=True) for case in between(tf, much)
    ] + list(ends(ways))
    assert len(cases) == 300
    demo = sorted(
        [*mk.flat_cases(), *mk.curve_cases(), *mk.other_cases()], key=lambda case: case["id"]
    )
    cases += [case | {"id": f"demo-{case['id']}"} for case in demo]
    for case in cases:
        case.pop("constants")
    assert len(cases) == len({case["id"] for case in cases}) == 371
    return cases


def digest(case):
    """SHA-256 of the case as canonical JSON (keys sorted, no spaces, UTF-8)."""
    return hashlib.sha256(
        json.dumps(case, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def compared(result):
    """What two programs are compared on. Shares, g, E, delta to 1e-9; all the rest exactly."""
    basis, inside = result["basis"], result["inside"]
    return {
        "p_up": result["p_up"],
        "p_down": result["p_down"],
        "p_still": result["p_still"],
        "shown": [result["shown"][x] for x in ("up", "down", "still")],
        "flags": result["flags"],
        "K_used": basis["K_used"],
        "T": basis["T"],
        "D": basis["D"],
        "candles": basis["candles"],
        "missing": basis["missing"],
        "rung": basis["rung"],
        "size_from": basis["size_from"],
        "from_ms": inside["close_time_ms"],
        "end_ms": inside["end_time_ms"],
        "g": inside["g"],
        "E": inside["E"],
        "delta": inside["delta"],
    }
