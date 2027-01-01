"""Writes cases_demo.json: 71 made-up cases for SPEC_7 section 2 as SPEC_7A reads it, all seven
ways among them.

Every price comes from the generator below (fixed seed); no real price is read.
Time is counted here with the
calendar of `datetime`, not with the index functions of p3_ref.py, so that the two check each other.
Run: /Users/kha/.local/bin/python3.12 -B make_cases.py
"""

import json
import math
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

SEED = 20261229
STEP = {
    "15m": timedelta(minutes=15),
    "1H": timedelta(hours=1),
    "4H": timedelta(hours=4),
    "1D": timedelta(days=1),
    "1W": timedelta(days=7),
}
WINDOW = {"15m": 800, "1H": 800, "4H": 800, "1D": 204, "1W": 204, "1M": 28}
SIGMA = {"15m": 0.0045, "1H": 0.009, "4H": 0.018, "1D": 0.043}  # typical move of one candle


# ---------------------------------------------------------------- the calendar


def utc(text):
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def ms(moment):
    return (moment - datetime(1970, 1, 1, tzinfo=UTC)) // timedelta(milliseconds=1)


def when(milliseconds):
    return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=milliseconds)


def shift(tf, opened, periods):
    if tf != "1M":
        return opened + periods * STEP[tf]
    months = opened.year * 12 + opened.month - 1 + periods
    return opened.replace(year=months // 12, month=months % 12 + 1)


def period(tf, moment):
    """Open time of the period that holds the moment."""
    midnight = moment.replace(hour=0, minute=0, second=0, microsecond=0)
    if tf == "1M":
        return midnight.replace(day=1)
    if tf == "1W":
        return midnight - timedelta(days=midnight.weekday())
    return midnight + (moment - midnight) // STEP[tf] * STEP[tf]


def last_closed(tf, moment):
    return shift(tf, period(tf, moment), -1)


# ---------------------------------------------------------------- made-up candles


def row(opened, prices, decimals, volume):
    """A candle from the prices inside it: [open time, open, high, low, close, quote volume]."""
    texts = [f"{price:.{decimals}f}" for price in (prices[0], max(prices), min(prices), prices[-1])]
    return [ms(opened), *texts, f"{volume:.2f}"]


def walk(rng, tf, last, count, price, sigma=None, decimals=4, avoid=0.0):
    """`count` candles up to the one that opens at `last`: moves with fat tails that come in
    clusters.

    With `avoid`, no close stands within that share of the close six candles before (for T = 0).
    """
    sigma = sigma or SIGMA[tf]
    rows, closes, heat, shock = [], [price], 1.0, 1.0
    for back in range(count - 1, -1, -1):
        heat = 0.04 + 0.88 * heat + 0.08 * shock * shock
        while True:
            burst = math.sqrt(heat * 0.6 / rng.gammavariate(2.5, 0.4))
            steps = [rng.gauss(0, 1) * burst / math.sqrt(5) for _ in range(5)]
            prices = [closes[-1]]
            for step in steps:
                prices.append(prices[-1] * math.exp(sigma * step))
            if len(closes) < 6 or abs(round(prices[-1], decimals) / closes[-6] - 1) > avoid:
                break
        shock = sum(steps)
        rows.append(row(shift(tf, last, -back), prices, decimals, rng.lognormvariate(11, 0.9)))
        closes.append(float(rows[-1][4]))
    return rows


def steady(rng, tf, last, count, peg, spread, decimals=4):
    """`count` candles of a token that stays near its peg."""
    rows, off, close = [], 0.0, peg
    for back in range(count - 1, -1, -1):
        off = 0.7 * off + rng.gauss(0, spread)
        inside = [close] + [peg * (1 + off + rng.gauss(0, spread / 2)) for _ in range(3)]
        rows.append(row(shift(tf, last, -back), inside, decimals, rng.lognormvariate(12, 0.6)))
        close = float(rows[-1][4])
    return rows


def merge(rows, tf):
    """Candles of a coarser timeframe; the first and the last may be cut short, as after a
    listing.
    """
    groups = {}
    for candle in rows:
        groups.setdefault(ms(period(tf, when(candle[0]))), []).append(candle)
    return [
        [
            opened,
            group[0][1],
            max((candle[2] for candle in group), key=float),
            min((candle[3] for candle in group), key=float),
            group[-1][4],
            f"{sum(float(candle[5]) for candle in group):.2f}",
        ]
        for opened, group in sorted(groups.items())
    ]


def closed(rows, tf, at):
    """What the exchange gives at the moment: the last closed candles, at most the window."""
    return [candle for candle in rows if shift(tf, when(candle[0]), 1) <= at][-WINDOW[tf] :]


def listed_on(rng, listing, at, price, frames, sigma=SIGMA["15m"]):
    """All candles of a coin listed at that moment, per timeframe, from one path of 15-minute
    candles.
    """
    last = last_closed("15m", at)
    quarters = walk(rng, "15m", last, (last - listing) // STEP["15m"] + 1, price, sigma)
    return {tf: closed(quarters if tf == "15m" else merge(quarters, tf), tf, at) for tf in frames}


def without(rows, places):
    """Leaves out the candles at these positions (negative: from the end)."""
    gone = {place % len(rows) for place in places}
    return [candle for position, candle in enumerate(rows) if position not in gone]


def scaled(candle, factor, decimals=4):
    return [
        candle[0],
        *(f"{float(price) * factor:.{decimals}f}" for price in candle[1:5]),
        candle[5],
    ]


# ---------------------------------------------------------------- cases


def cell(name, what, constants, tf, at, candles, **other):
    """One case; everything that is not said is ordinary."""
    last = candles[-1][4] if candles else None
    price = f"{float(last) * 1.0013:.4f}" if last else None
    return {
        "id": name,
        "what": what,
        "constants": constants,
        "timeframe": tf,
        "request_time_ms": ms(at),
        "request_price": price,
        "band": "0.0021",
        "venue": "BINANCE",
        "listed_pegged": False,
        "requested": WINDOW[tf],
        "short_request": False,
        "candles": candles,
        "daily": [],
        "finer": {},
    } | other


def rng_of(name):
    return random.Random(f"{SEED}:{name}")


def ordinary(name, what, constants, tf, at, price, count=None, sigma=None, avoid=0.0, **other):
    """A cell with a plain history of `count` candles (default: the whole window)."""
    rng, at, count = rng_of(name), utc(at), count or WINDOW[tf]
    last = last_closed(tf, at)
    if tf not in ("1W", "1M"):
        return cell(
            name,
            what,
            constants,
            tf,
            at,
            walk(rng, tf, last, count, price, sigma, avoid=avoid),
            **other,
        )
    first = shift(tf, last, 1 - count)
    today = last_closed("1D", at)
    days = walk(rng, "1D", today, (today - first).days + 1, price, sigma)
    daily = days_for(days, tf, at) if constants == "curve" else []
    return cell(
        name, what, constants, tf, at, closed(merge(days, tf), tf, at), daily=daily, **other
    )


def days_for(days, tf, at):
    """The daily candles behind a size on 1W and 1M: the last 204 up to the close of the last
    closed week or month.
    """
    return closed(days, "1D", period(tf, at))


def flat_cases():
    yield ordinary("f01", "ordinary", "flat", "15m", "2026-05-15T10:03", 42.0)
    yield ordinary("f02", "ordinary", "flat", "1H", "2026-03-11T17:08", 3.1, band="0.00205")
    yield ordinary(
        "f03",
        "ordinary, the band with a spread",
        "flat",
        "4H",
        "2026-04-02T12:25",
        187.0,
        band="0.0023475",
    )
    yield ordinary(
        "f04",
        "ordinary; REQ on, 70 minutes after the close",
        "flat",
        "1D",
        "2026-02-17T01:10",
        61.0,
    )
    yield ordinary("f05", "ordinary, 204 weeks from Monday", "flat", "1W", "2026-05-06T09:00", 12.0)
    yield ordinary(
        "f06",
        "ordinary, 28 months from February 2024 (29 days); REQ on",
        "flat",
        "1M",
        "2026-06-03T06:30",
        9.0,
    )
    yield ordinary(
        "f07",
        "363 candles: 119 outcomes, 60 of them apart",
        "flat",
        "1H",
        "2026-01-20T05:02",
        0.84,
        count=363,
    )
    yield from flat_missing()
    yield from flat_bad_rows()
    yield ordinary("f12", "young: 120 candles", "flat", "1H", "2026-04-22T13:31", 5.5, count=120)
    yield from flat_pegged()
    yield ordinary("f18", "T = 0", "flat", "4H", "2026-02-03T08:11", 0.65, sigma=0.03, avoid=0.0045)
    yield flat_halt()
    yield from flat_requests()
    yield from flat_table_ends()


def flat_halt():
    at = utc("2025-11-23T09:07")
    rows = walk(rng_of("f19"), "1H", last_closed("1H", at), 800, 1.9)
    for candle in rows[700:730]:
        candle[1:] = [rows[699][4]] * 4 + ["0"]
    rows[730][1] = rows[699][4]
    rows[730][2], rows[730][3] = max(rows[730][1:5], key=float), min(rows[730][1:5], key=float)
    return cell(
        "f19",
        "30 hours without a trade: the first 23 count, the last 7 do not",
        "flat",
        "1H",
        at,
        rows,
    )


def flat_missing():
    at = utc("2025-10-08T22:10")
    rng = rng_of("f08")
    rows = walk(rng, "1H", last_closed("1H", at), 826, 27.0)
    gone = [*rng.sample([*range(5, 540), *range(560, 820)], 25), 550]
    rows = rows[:551] + [scaled(candle, 0.4) for candle in rows[551:]]
    what = (
        "26 candles missing, 800 came; behind one of the gaps the price stands 60% lower, a break"
    )
    yield cell("f08", what, "flat", "1H", at, without(rows, gone))
    at = utc("2025-08-14T03:00")
    rng = rng_of("f09")
    rows = walk(rng, "1D", last_closed("1D", at), 216, 340.0)
    gone = [30, 31, 32, 33, 34, 71, 104, 105, 150, 177, 201, 209]
    yield cell("f09", "204 days came from 216 places", "flat", "1D", at, without(rows, gone))


def flat_bad_rows():
    at = utc("2025-09-19T16:45")
    rng = rng_of("f10")
    rows = walk(rng, "4H", last_closed("4H", at), 800, 15.0)
    out = []
    for position, candle in enumerate(rows):
        out.append(candle)
        if position in (
            411,
            498,
            534,
            582,
            663,
            732,
            777,
        ):  # another close under the same open time
            out.append(
                [
                    *candle[:4],
                    f"{(float(candle[2]) + float(candle[3])) / 2 + 0.0001:.4f}",
                    candle[5],
                ]
            )
        if position in (350, 351, 352, 599, 600, 601):  # the same row twice
            out.append(list(candle))
        if position in (449, 450, 451, 677, 678, 679):  # the same numbers written otherwise
            out.append([candle[0], *(f"{text}00" for text in candle[1:6])])
    yield cell("f10", "7 conflicting duplicates, 12 harmless ones", "flat", "4H", at, out)
    at = utc("2025-12-01T07:32")
    rng = rng_of("f11")
    rows = walk(rng, "15m", last_closed("15m", at), 800, 88.0)
    for position in (459, 460, 461, 649):
        rows[position] = [*rows[position][:5], "0"]  # nothing traded: these four count
    for position in range(
        505, 517
    ):  # the close or the open lies below the low (first six) or above the high
        edge, step = (3, -0.01) if position < 511 else (2, 0.01)
        outside = f"{float(rows[position][edge]) + step:.4f}"
        rows[position][1 if position % 2 else 4] = outside
    for position in (703, 704, 705):  # not on the grid
        rows[position] = [rows[position][0] + 420_000, *rows[position][1:]]
    rows[727] = [*rows[727][:3], "0", *rows[727][4:]]
    yield cell(
        "f11", "16 rows that do not count and 4 without a trade that do", "flat", "15m", at, rows
    )


def flat_pegged():
    at = utc("2026-03-09T20:00")
    days = steady(rng_of("f13"), "1D", last_closed("1D", at), 110, 1.0, 0.0002)
    rows = closed(merge(days, "1M"), "1M", at)
    yield cell(
        "f13",
        "young and pegged: a listed token with four closes",
        "flat",
        "1M",
        at,
        rows,
        listed_pegged=True,
    )
    at = utc("2026-03-02T11:20")
    rows = steady(rng_of("f14"), "15m", last_closed("15m", at), 800, 1.0, 0.00012)
    yield cell("f14", "pegged, T = K'", "flat", "15m", at, rows, listed_pegged=True)
    at = utc("2026-01-13T20:50")
    rows = steady(rng_of("f15"), "4H", last_closed("4H", at), 800, 1.0, 0.0003)
    rows[-7] = [rows[-7][0], rows[-7][1], rows[-7][2], "0.9702", "0.9750", rows[-7][5]]
    rows[-6] = [rows[-6][0], "0.9750", "0.9991", "0.9744", "0.9987", rows[-6][5]]
    what = (
        "depeg: a close 2.5% off, the sixth from the end on the seventh place, "
        "because one candle is missing"
    )
    yield cell("f15", what, "flat", "4H", at, without(rows, [-3]), listed_pegged=True)
    at = utc("2025-07-04T00:40")
    rows = steady(rng_of("f16"), "1D", last_closed("1D", at), 204, 1.0, 0.0007)
    rows[-5] = [rows[-5][0], rows[-5][1], rows[-5][2], "0.9777", "0.9800", rows[-5][5]]
    rows[-4] = [rows[-4][0], "0.9800", "1.0008", "0.9796", "0.9993", rows[-4][5]]
    what = "one of the last six closes exactly 2% off the dollar: stays PEGGED"
    yield cell("f16", what, "flat", "1D", at, rows, listed_pegged=True)
    at = utc("2025-05-02T18:00")
    days = steady(rng_of("f17"), "1D", last_closed("1D", at), 25 * 30, 1.0, 0.0002)
    rows = closed(merge(days, "1M"), "1M", at)
    yield cell("f17", "pegged for 25 months, T = K'", "flat", "1M", at, rows, listed_pegged=True)


def flat_requests():
    yield ordinary(
        "f20",
        "short request: 500 of 800",
        "flat",
        "1H",
        "2026-05-21T09:14",
        7.7,
        count=500,
        short_request=True,
    )
    yield ordinary("f21", "another exchange", "flat", "4H", "2026-05-30T04:09", 23.0, venue="OKX")
    at = utc("2026-04-28T10:00")
    rows = walk(rng_of("f22"), "1H", utc("2026-04-28T07:00"), 800, 310.0)
    yield cell(
        "f22", "stale: two hours after the last candle, f = 1/3; REQ off", "flat", "1H", at, rows
    )
    yield ordinary(
        "f23", "between candles, f = 0.1; REQ on", "flat", "1D", "2026-03-24T14:24", 118.0
    )
    what = (
        "last day of a month of 31 days: f = 30.5 / 181 is above 1/6 though no candle is late; "
        "REQ on"
    )
    yield ordinary("f24", what, "flat", "1M", "2026-01-31T12:00", 77.0)
    yield ordinary(
        "f25",
        "REQ on, but no price at the request",
        "flat",
        "1D",
        "2026-03-25T12:00",
        64.0,
        request_price=None,
    )
    yield cell(
        "f26",
        "no price and nothing saved",
        "flat",
        "4H",
        utc("2026-05-05T05:05"),
        [],
        band="0.0034",
    )


def flat_table_ends():
    yield ordinary(
        "f27", "a band beyond the table", "flat", "1H", "2025-06-18T23:04", 0.41, band="0.0315"
    )
    yield ordinary(
        "f28",
        "a band on the table's last knot",
        "flat",
        "15m",
        "2025-06-19T12:46",
        1.7,
        band="0.02",
    )
    # Every second pair of the lattice starts at 265 and ends on the edge of the band or one tick
    # beyond it.
    at = utc("2025-07-16T15:03")
    rng, last = rng_of("f29"), last_closed("1H", at)
    ends = ("265.5565", "264.4435", "265.5566", "264.4434")
    rows, before = [], "265.0000"
    for back in range(799, -1, -1):
        opened = shift("1H", last, -back)
        turn, rest = divmod(ms(opened) // 3_600_000, 3)
        close = f"{265 + rng.gauss(0, 0.6):.4f}"
        if rest == 2:
            close = "265.0000" if turn % 4 < 2 else ends[turn // 4 % 4]
        high, low = max(before, close, key=float), min(before, close, key=float)
        rows.append(
            [
                ms(opened),
                before,
                f"{float(high) + 0.2:.4f}",
                f"{float(low) - 0.2:.4f}",
                close,
                "91000.00",
            ]
        )
        before = close
    yield cell("f29", "outcomes exactly on both edges of the band", "flat", "1H", at, rows)


def curve_cases():
    yield ordinary(
        "c01",
        "ordinary, rung H; the next six bars run into Saturday",
        "curve",
        "15m",
        "2026-05-15T23:48",
        42.0,
    )
    yield ordinary("c02", "ordinary, rung E", "curve", "1H", "2026-03-11T17:08", 3.1)
    yield ordinary(
        "c03",
        "ordinary, rung H; REQ on, 20 minutes after the close",
        "curve",
        "4H",
        "2026-04-10T16:20",
        187.0,
    )
    yield ordinary(
        "c04",
        "ordinary, rung H; the oldest anchor has exactly 24 returns",
        "curve",
        "1D",
        "2026-02-23T01:10",
        61.0,
    )
    yield ordinary(
        "c05",
        "ordinary, rung H on days; Thursday noon, REQ on",
        "curve",
        "1W",
        "2026-05-07T12:00",
        12.0,
    )
    yield ordinary(
        "c06",
        "ordinary, rung E on days; the six months hold 29 February 2024",
        "curve",
        "1M",
        "2023-12-12T06:30",
        9.0,
    )
    yield from curve_missing()
    yield from curve_bad_rows()
    yield from curve_young()
    yield from curve_pegged()
    yield ordinary("c25", "T = 0", "curve", "1D", "2025-11-23T00:07", 1.9, sigma=0.06, avoid=0.0045)
    what = "short request: 100 of 800; rung H can still be formed"
    yield ordinary(
        "c26", what, "curve", "4H", "2026-05-21T09:14", 7.7, count=100, short_request=True
    )
    at = utc("2026-04-28T13:30")
    rows = walk(rng_of("c27"), "4H", utc("2026-04-27T16:00"), 800, 310.0)
    yield cell("c27", "stale, f = 0.73 cut to 0.5; REQ on", "curve", "4H", at, rows)
    yield ordinary(
        "c28",
        "between candles, f = 0.15; REQ on",
        "curve",
        "4H",
        "2026-06-10T11:36",
        55.0,
        band="0.0026",
    )
    what = "a wild coin: z below the curve's lower end"
    yield ordinary("c29", what, "curve", "1M", "2025-03-05T17:00", 30.0, sigma=0.1)
    what = "no price and nothing saved, a token on the list"
    yield cell("c30", what, "curve", "1H", utc("2026-05-05T05:05"), [], listed_pegged=True)


def curve_missing():
    at = utc("2025-10-08T22:10")
    rng = rng_of("c07")
    rows = walk(rng, "1H", last_closed("1H", at), 824, 27.0)
    gone = [*rng.sample(range(5, 780), 19), 806, 811, 812, 816, 820]
    yield cell(
        "c07",
        "24 candles missing, five of them near the end; rung E",
        "curve",
        "1H",
        at,
        without(rows, gone),
    )
    at = utc("2025-12-17T08:35")
    rows = walk(rng_of("c08"), "4H", last_closed("4H", at), 801, 95.0)
    what = "the candle before the last is missing: RV_1 cannot be formed, rung H falls to E"
    yield cell("c08", what, "curve", "4H", at, without(rows, [-2]))
    at = utc("2026-01-07T14:17")
    rows = walk(rng_of("c09"), "15m", last_closed("15m", at), 802, 640.0)
    what = "exactly three of the last six returns exist: rung H holds"
    yield cell("c09", what, "curve", "15m", at, without(rows, [-4, -7]))
    at = utc("2025-11-05T10:00")
    days = walk(rng_of("c11"), "1D", last_closed("1D", at), 204 * 7 + 9, 18.0)
    daily = without(days_for(days, "1W", at), [12, 13, 60, 99, 140, 171, 190, 196])
    weeks = without(closed(merge(days, "1W"), "1W", at), [100, 101])
    yield cell(
        "c11",
        "eight days and two weeks missing; rung H on days",
        "curve",
        "1W",
        at,
        weeks,
        daily=daily,
    )


def curve_bad_rows():
    at = utc("2025-08-20T02:00")
    rows = walk(rng_of("c10"), "1D", last_closed("1D", at), 204, 4.4)
    for position in (40, 41, 88, 120, 151, 180):
        rows[position] = [*rows[position][:5], "0.00"]
    yield cell(
        "c10",
        "204 closed days, six without a trade: 198 count, so no own count",
        "curve",
        "1D",
        at,
        rows,
    )
    at = utc("2025-12-29T19:12")
    rows = walk(rng_of("c12"), "4H", last_closed("4H", at), 800, 71.0)
    again = [
        [*candle[:5], f"{float(candle[5]) + 1:.2f}"]
        for candle in (rows[420], rows[672], rows[790], rows[-1])
    ]
    what = (
        "four candles came in two different rows, the newest among them: "
        "the event starts one candle earlier"
    )
    yield cell("c12", what, "curve", "4H", at, sorted(rows + again, key=lambda candle: candle[0]))
    at = utc("2026-02-11T06:06")
    rows = walk(rng_of("c13"), "1H", last_closed("1H", at), 800, 2.6)
    jumped = [scaled(candle, 1.8) for candle in rows[-40:]]
    what = (
        "a jump of about 80% between a close and the next open, 40 candles before the end: a break"
    )
    yield cell("c13", what, "curve", "1H", at, rows[:-40] + jumped)


def curve_young():
    finer = ("15m",)
    at, rng = utc("2026-04-09T15:09"), rng_of("c14")
    coin = listed_on(rng, utc("2026-04-08T08:00"), at, 1.2, ("1H", *finer))
    yield cell(
        "c14",
        "young: 31 candles, 30 returns, its own size",
        "curve",
        "1H",
        at,
        coin.pop("1H"),
        finer=coin,
    )
    at, rng = utc("2026-04-09T14:09"), rng_of("c15")
    coin = listed_on(rng, utc("2026-04-08T08:00"), at, 1.2, ("1H", *finer))
    yield cell(
        "c15",
        "young: 30 candles, 29 returns, size from 15m",
        "curve",
        "1H",
        at,
        coin.pop("1H"),
        finer=coin,
    )
    yield ordinary(
        "c16",
        "young: 60 days, rung H can be formed",
        "curve",
        "1D",
        "2026-04-15T00:30",
        0.33,
        count=60,
    )
    yield ordinary(
        "c17",
        "young: 40 candles, rung H falls to E",
        "curve",
        "4H",
        "2026-04-15T04:30",
        0.33,
        count=40,
    )
    finer = ("4H", "1H", "15m")
    at, rng = utc("2026-04-11T09:10"), rng_of("c18")
    coin = listed_on(rng, utc("2026-04-06T00:00"), at, 14.0, ("1D", *finer))
    what = (
        "young: 5 days; 4H has 29 returns at the anchor's close (31 at the request), "
        "so the size comes from 1H"
    )
    yield cell("c18", what, "curve", "1D", at, coin.pop("1D"), finer=coin)
    yield ordinary(
        "c19",
        "young: 12 weeks, 84 days: size from days, rung H falls to E",
        "curve",
        "1W",
        "2026-03-11T10:00",
        6.0,
        count=12,
    )
    at, rng = utc("2024-02-20T11:00"), rng_of("c20")
    coin = listed_on(rng, utc("2024-01-10T06:00"), at, 3.0, ("1M", "1D", *finer))
    what = "young: one month; 21 daily returns up to the anchor's close, so the size comes from 4H"
    daily = days_for(coin.pop("1D"), "1M", at)
    yield cell("c20", what, "curve", "1M", at, coin.pop("1M"), daily=daily, finer=coin)
    what = "young: 12 candles and nothing finer: the size of new coins"
    yield ordinary("c21", what, "curve", "15m", "2026-04-08T11:02", 0.9, count=12)
    at, rng = utc("2026-03-20T15:30"), rng_of("c22")
    coin = listed_on(rng, utc("2026-03-17T08:00"), at, 8.0, ("1D", *finer))
    what = "young: listed on Tuesday, no closed week yet; REQ on"
    yield cell(
        "c22",
        what,
        "curve",
        "1W",
        at,
        [],
        request_price=coin["15m"][-1][4],
        daily=coin.pop("1D"),
        finer=coin,
    )


def curve_pegged():
    at = utc("2026-03-02T11:20")
    rows = steady(rng_of("c23"), "1H", last_closed("1H", at), 800, 1.0, 0.00006)
    what = "pegged: z beyond the curve's upper end, T = K'"
    yield cell("c23", what, "curve", "1H", at, rows, listed_pegged=True)
    at = utc("2026-01-13T20:50")
    rows = steady(rng_of("c24"), "4H", last_closed("4H", at), 800, 1.0, 0.0006)
    rows[-2] = [rows[-2][0], rows[-2][1], rows[-2][2], "0.9611", "0.9688", rows[-2][5]]
    rows[-1] = [rows[-1][0], "0.9688", "0.9956", "0.9672", "0.9941", rows[-1][5]]
    yield cell("c24", "depeg on the curve rung", "curve", "4H", at, rows, listed_pegged=True)
    at = utc("2026-02-26T09:01")
    last = last_closed("1H", at)
    rows = [
        [ms(shift("1H", last, -back)), "0.0512", "0.0512", "0.0512", "0.0512", "15.00"]
        for back in range(799, -1, -1)
    ]
    what = "a price that never moves: the size stands at 1e-9, T = K'"
    yield cell("c31", what, "curve", "1H", at, rows, request_price="0.0512")


def other_cases():
    """The ways that the first two sets do not use: P, N, and the curves without an own count on
    15m and 1H.
    """
    yield ordinary("o01", "way CH0", "other", "15m", "2026-05-13T18:32", 27.0)
    yield ordinary("o02", "way CE0", "other", "1H", "2026-02-05T03:04", 6.6)
    yield ordinary("o03", "way N", "other", "4H", "2026-01-29T13:21", 140.0)
    yield ordinary(
        "o04", "way N, T = 0", "other", "4H", "2026-02-03T08:11", 0.65, sigma=0.03, avoid=0.0045
    )
    at = utc("2026-03-02T11:20")
    rows = steady(rng_of("o05"), "4H", last_closed("4H", at), 800, 1.0, 0.00012)
    yield cell("o05", "way N, T = K'", "other", "4H", at, rows, listed_pegged=True)
    yield ordinary(
        "o06",
        "way N, 150 candles: no own count, so N is P",
        "other",
        "4H",
        "2026-04-15T04:30",
        0.33,
        count=150,
    )
    what = "way N after a short request: no own count, so N is P"
    yield ordinary(
        "o07", what, "other", "4H", "2026-05-21T09:14", 7.7, count=600, short_request=True
    )
    yield ordinary("o08", "way P", "other", "1D", "2026-02-17T01:10", 61.0)
    at = utc("2025-07-04T00:40")
    rows = steady(rng_of("o09"), "1D", last_closed("1D", at), 204, 1.0, 0.0005)
    yield cell("o09", "way P, a token near its peg", "other", "1D", at, rows, listed_pegged=True)
    yield ordinary("o10", "way N, 204 weeks", "other", "1W", "2026-05-06T09:00", 12.0)
    yield ordinary("o11", "way N, 28 months", "other", "1M", "2026-06-03T06:30", 9.0)


def main():
    order = ("flat", "curve", "other")
    cases = [*flat_cases(), *curve_cases(), *other_cases()]
    cases.sort(key=lambda case: (order.index(case["constants"]), case["id"]))
    lines = ",\n".join(
        json.dumps(case, ensure_ascii=False, separators=(",", ":")) for case in cases
    )
    text = f'{{"made_by":"make_cases.py","seed":{SEED},"cases":[\n{lines}\n]}}\n'
    assert len(cases) == len({case["id"] for case in cases}) == 71
    Path(__file__).with_name("cases_demo.json").write_text(text, encoding="utf-8")
    print(len(cases), "cases,", len(text), "characters")


if __name__ == "__main__":
    main()
