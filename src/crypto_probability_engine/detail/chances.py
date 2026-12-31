"""Display the PCT-1 shares for a closed-candle window."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal, localcontext

from crypto_probability_engine.adapters.long_candles import LONG_BARS, LONG_TIMEFRAMES, LongCandles
from crypto_probability_engine.adapters.types import MarketCandle, MarketSnapshot
from crypto_probability_engine.detail.board_display import OLD_AFTER_THE_NEXT_CLOSE
from crypto_probability_engine.execution_realism.realism import compute_execution_realism
from crypto_probability_engine.features.liquidity_depth import compute_liquidity_depth
from crypto_probability_engine.normalizers.bar_time import bar_close
from crypto_probability_engine.quant.shares_constants import SHARES_CONSTANTS_SHA256
from crypto_probability_engine.quant.shares_estimator import (
    ShareRow,
    SharesInput,
    SharesResult,
    estimate_shares,
)

_FRAMES = {
    "15m": ("15 phút", "1 giờ 30 phút"),
    "1H": ("1 giờ", "6 giờ"),
    "4H": ("4 giờ", "24 giờ"),
    "1D": ("1 ngày", "6 ngày"),
    "1W": ("1 tuần", "6 tuần"),
    "1M": ("1 tháng", "6 tháng"),
}
_UNTRIED = frozenset("BTC ETH SOL BNB XRP ADA DOGE WBTC WBETH BETH BNSOL".split())
# Up to here the two prices of the still line may be called close to each other.
_NARROW_BAND = 0.01
# Under this price in dollars a dollar token no longer keeps its value.
_OFF_THE_DOLLAR = Decimal("0.99")
_DOLLAR_CAUTIONS = {
    "NOW": "có thể sai nhiều: giá đang thấp hơn hẳn 1 đô",
    "BACK": "có thể sai nhiều: giá vừa rớt xa khỏi 1 đô rồi về lại",
}
_DOLLAR_NOTICES = {
    None: "Coin này được thiết kế để giữ giá gần 1 đô. Nó vẫn có thể mất neo và giảm mạnh.",
    "NOW": (
        "Coin này được thiết kế để giữ giá gần 1 đô, nhưng giá của nó đang thấp hơn hẳn mức đó. "
        "Cách tính này dành cho lúc nó còn giữ được giá, nên ba số dưới đây có thể sai nhiều: "
        "số đứng yên quá cao, hai số kia quá thấp. Nó có thể còn giảm mạnh."
    ),
    "BACK": (
        "Coin này được thiết kế để giữ giá gần 1 đô. Lúc bắt đầu tính, giá của nó thấp hơn hẳn "
        "mức đó; đến lúc phân tích đã về gần 1 đô. Cách tính này dành cho lúc nó giữ được giá, "
        "nên ba số dưới đây có thể sai nhiều: số đứng yên quá cao, hai số kia quá thấp. "
        "Nó có thể lại giảm mạnh."
    ),
}
# A day further back than this is named with its year.
_NEEDS_A_YEAR = timedelta(days=180)
_VIETNAM = timezone(timedelta(hours=7))
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_NO_JUDGEMENT = "Phần kiểm tra ở trên cần đủ dữ liệu của chính coin này, nên chưa đánh giá được."
_OLD_PRICES = "Phần kiểm tra ở trên dừng lại vì giá đã cũ."
_NO_COUNT = "App chưa đếm được riêng coin này."
_SHORT_REQUEST = "Lần này app không lấy đủ giá cũ của coin này."
_HALF_LINE = (
    "App ước tính khả năng giá gần như đứng yên rồi chia đều phần còn lại cho lên và xuống. "
    "Hai số bằng nhau vì app chưa biết hướng nào dễ xảy ra hơn."
)
_CLOSING_LINE = (
    "Phần đứng yên ước tính từ giá cũ, chưa biết có đúng với giá sắp tới không. "
    "Không phải lời khuyên mua bán."
)


def format_price(value: Decimal, *, start_price: Decimal) -> str:
    """Use the start price's precision for every price in the block."""
    if start_price >= 10:
        decimals = 2
    elif start_price >= 1:
        decimals = 4
    else:
        decimals = 3 - start_price.adjusted()
    return format(value, f",.{decimals}f").translate(str.maketrans(",.", ".,"))


def build_chances(
    *,
    request: SharesInput,
    constants: Mapping | None,
    base_asset: str,
    no_spread: bool,
    no_judgement: bool,
    stale: bool = False,
    broken: bool = False,
) -> dict | None:
    """``stale`` and ``broken`` say why the check above refused: old prices, a missing stretch."""
    if constants is None:
        return None

    result = estimate_shares(request, constants)
    timeframe = request.timeframe
    frame, horizon = _FRAMES[timeframe]
    title = f"Khả năng giá sau {horizon}"
    span = f"Ở khung {frame}, app nhìn xa {horizon}"
    start = _EPOCH + timedelta(milliseconds=result.from_ms)
    end = _EPOCH + timedelta(milliseconds=result.end_ms)
    span_over = still_line = age = None
    if result.start_price is not None:
        span, span_over, still_line = _price_lines(
            result,
            span,
            horizon,
            start,
            end,
            now=_EPOCH + timedelta(milliseconds=request.request_time_ms),
            dollar_token=request.pegged,
            timeframe=timeframe,
        )
        age = {
            "from_utc": _utc(start),
            "old_from_utc": _utc(bar_close(start, timeframe) + OLD_AFTER_THE_NEXT_CLOSE),
            "over_from_utc": _utc(end),
        }
    else:
        span += "."

    notices = []
    if base_asset in _UNTRIED:
        notices.append("Cách tính này chưa được kiểm tra trên coin này.")
    off_the_dollar = None
    if request.pegged:
        off_the_dollar = _off_the_dollar(result.start_price, request.request_price)
        notices.append(_DOLLAR_NOTICES[off_the_dollar])

    figures = tuple(
        figure.replace(".", ",")
        for figure in (result.shown_up, result.shown_still, result.shown_down)
    )
    line, join_line = _source_lines(
        result,
        timeframe,
        horizon,
        figures[1],
        no_judgement=no_judgement,
        stale=stale,
        broken=broken,
    )
    borrowed = result.K_used == 0 and timeframe != "1M"
    words = ("lên", "đứng yên", "xuống")
    tiles = [
        {"key": key, "label": f"Khả năng {word}", "figure": figure}
        for key, word, figure in zip(("up", "still", "down"), words, figures, strict=True)
    ]
    shares = {"up": result.p_up, "still": result.p_still, "down": result.p_down}
    board = None
    if timeframe == "4H":
        caution = None
        if off_the_dollar:
            caution = _DOLLAR_CAUTIONS[off_the_dollar]
        elif borrowed:
            caution = "mượn từ đồng đô la khác" if _dollar_peers(result) else "mượn từ coin khác"
        board = {
            "title": "Khả năng sau 24 giờ" + (", " if caution else " (cộng lại là 100%)"),
            "caution": caution,
            "widths": [share * 100 for share in shares.values()],
            "labels": [f"{word} {figure}" for word, figure in zip(words, figures, strict=True)],
            "over_from_utc": _utc(end),
        }

    return {
        "schema": "chances.v1",
        "timeframe": timeframe,
        "title": title,
        "title_over": f"{title}: đã qua" if age is not None else None,
        "span_line": span,
        "span_line_over": span_over,
        "notices": notices,
        "source": {"line": line, "before_tiles": borrowed},
        "join_line": join_line,
        "tiles": tiles,
        "half_line": _HALF_LINE,
        "still_line": still_line,
        "closing_line": _CLOSING_LINE,
        "board": board,
        "age": age,
        "raw": {
            "shares": shares,
            "flags": [*result.flags, *(["NO_SPREAD"] if no_spread else [])],
            "K_used": result.K_used,
            "T": result.T,
            "D": result.D,
            "way": result.way,
            "rung": result.rung,
            "size_from": result.size_from,
            "band": result.band,
            "provider": request.venue.lower(),
            "constants_sha256": SHARES_CONSTANTS_SHA256,
        },
    }


def _price_lines(
    result: SharesResult,
    span: str,
    horizon: str,
    start: datetime,
    end: datetime,
    *,
    now: datetime,
    dollar_token: bool,
    timeframe: str,
) -> tuple[str, str, str]:
    start_price = result.start_price
    if start_price is None or result.still_low is None or result.still_high is None:
        raise ValueError("the price band needs a starting price and both edges")
    year = now - start > _NEEDS_A_YEAR
    first, last = _local(start, year=year), _local(end, year=year)
    begin = format_price(start_price, start_price=start_price)
    low = format_price(result.still_low, start_price=start_price)
    high = format_price(result.still_high, start_price=start_price)
    span += f": từ {first} đến {last}. Lên hay xuống là so với giá lúc bắt đầu, {begin} đô."
    move = result.move_since_close
    if move is not None:
        span += f" Đến lúc phân tích, {_local(now)}, giá "
        if abs(move) < 0.0005:
            span += "gần như chưa đổi."
        else:
            direction = "tăng" if move > 0 else "giảm"
            with localcontext() as context:
                context.rounding = ROUND_HALF_UP
                percent = abs(Decimal(str(move))) * 100
                movement = f"{direction} {percent:.1f}%".replace(".", ",")
            span += (
                f"đã {movement}. Ba số dưới đây tính từ trước khi giá đổi như vậy; "
                "từ giờ giá đi hướng nào thì app không biết."
            )
    over = f"Đã qua, không dùng nữa. Ba số này nói về khoảng từ {first} (giá {begin} đô) đến {last}"
    if now < end:
        over += ". Phân tích lại để có số mới."
    else:
        # Over already at the request: asking once more gives the same.
        over += (
            ", vì app không lấy được giá nào mới hơn. "
            "Có thể coin này đã ngừng giao dịch ở nơi app lấy giá. "
            "Phân tích lại ngay cũng chưa chắc có số mới."
        )
    still = f"Tính là gần như đứng yên nếu lúc {last} giá nằm giữa {low} và {high}."
    if timeframe in LONG_TIMEFRAMES or dollar_token or result.band > _NARROW_BAND:
        still += f" Trong {horizon} đó giá vẫn có thể đi rất xa rồi quay về."
    else:
        still += " Khoảng đó rất hẹp, nên nhìn càng xa thì số đứng yên càng nhỏ."
    return span, over, still


def _off_the_dollar(start: Decimal | None, now: Decimal | float | str | None) -> str | None:
    """Whether a dollar token is far below its dollar ("NOW"), or was at the start and is back.

    An exchange that has no last price may say 0: that is no price.
    """
    price = Decimal(str(now or 0)) or None
    if all(known is None or known >= _OFF_THE_DOLLAR for known in (start, price)):
        return None
    return "NOW" if price is None or price < _OFF_THE_DOLLAR else "BACK"


def _dollar_peers(result: SharesResult) -> bool:
    """Only the flat table has a row of the dollar tokens; the curves know one kind of coin."""
    return "PEGGED" in result.flags and result.rung == "FLAT"


def _source_lines(
    result: SharesResult,
    timeframe: str,
    horizon: str,
    figure: str,
    *,
    no_judgement: bool,
    stale: bool,
    broken: bool,
) -> tuple[str, str | None]:
    pegged = _dollar_peers(result)
    peers = "các đồng đô la khác" if pegged else "các coin khác"
    if timeframe == "1M":
        all_coins = "các đồng đô la" if pegged else "mọi coin"
        reason = (_OLD_PRICES if stale else _NO_JUDGEMENT) if no_judgement else None
        return f"Số đứng yên này tính chung từ {all_coins}, không phải của riêng coin này.", reason

    if result.K_used == 0:
        first = _NO_COUNT
        if no_judgement:
            first = _OLD_PRICES if stale else _NO_JUDGEMENT
        elif "SHORT_REQUEST" in result.flags:
            first = _SHORT_REQUEST
        if timeframe in {"15m", "1H"} and (
            result.size_from == "OWN" or result.size_from.startswith("FINER:")
        ):
            return (
                f"{first} Ba số dưới đây lấy mức biến động của chính nó, "
                f"rồi ghép với số liệu của {peers}.",
                None,
            )
        return f"{first} Ba số dưới đây mượn từ {peers}, chưa phải của riêng nó.", None

    if result.own_from_ms is None or result.own_to_ms is None:
        raise ValueError("the count needs its window")
    span = _count_span(result.own_to_ms - result.own_from_ms)
    counted = (
        f"{result.T} quãng gần như đứng yên."
        if result.T
        else "không quãng nào gần như đứng yên. Chưa thấy không có nghĩa là không thể."
    )
    line = (
        f"Riêng coin này: app xem lại {result.K_used} quãng {horizon} gối nhau "
        f"trong khoảng {span} qua; {counted}"
    )
    if timeframe in LONG_TIMEFRAMES:
        line += f" Số {figure} ở trên lấy từ đó, rồi cân thêm với {peers}."
    else:
        line += f" Số {figure} ở trên tính từ chính coin này."

    join = None
    if no_judgement and stale:
        join = _OLD_PRICES
    elif no_judgement and broken and result.missing > 0:
        join = (
            "Phần kiểm tra ở trên dừng lại vì thiếu một đoạn giá. "
            "Ba số dưới đây vẫn tính từ chính coin này."
        )
    return line, join


def _count_span(milliseconds: int) -> str:
    hours = Decimal(milliseconds) / 3_600_000
    if hours < 48:
        value, unit = hours, "giờ"
    elif hours < 730 * 24:
        value, unit = hours / 24, "ngày"
    else:
        value, unit = hours / (Decimal("365.25") * 24), "năm"
    return f"{value.to_integral_value(rounding=ROUND_HALF_UP)} {unit}"


def _local(moment: datetime, *, year: bool = False) -> str:
    local = moment.astimezone(_VIETNAM)
    day = f"{local.day}/{local.month}"
    return f"{local:%H:%M} ngày {day}/{local.year}" if year else f"{local:%H:%M} ngày {day}"


def _utc(moment: datetime) -> str:
    return moment.isoformat().replace("+00:00", "Z")


def build_snapshot_chances(
    *,
    snapshot: MarketSnapshot,
    long_candles: LongCandles | None,
    constants: Mapping,
    base_asset: str,
    no_judgement: bool,
    round_trip_cost_frac: float | None = None,
    stale: bool = False,
) -> dict | None:
    """Adapt either a served snapshot or a refused one to the estimator."""
    timeframe = snapshot.timeframe
    candles = snapshot.candles
    finer = {}
    short_request = False
    if timeframe in LONG_TIMEFRAMES:
        extended = ()
        if (
            candles
            and long_candles is not None
            and long_candles.provider == snapshot.provider
            and long_candles.timeframe == timeframe
        ):
            cutoff = candles[-1].close_time_utc
            extended = tuple(
                candle for candle in long_candles.candles if candle.close_time_utc <= cutoff
            )
            if extended:
                # The two requests can stand on either side of a close: the same exchange's newest.
                last = extended[-1].open_time_utc
                extended += tuple(candle for candle in candles if candle.open_time_utc > last)
            finer = {
                frame: _rows([candle for candle in series if candle.close_time_utc <= cutoff])
                for frame, series in long_candles.finer.items()
            }
        short_request = not extended or len(extended) < len(candles)
        if not short_request:
            # Where both have a candle the analysis's own counts: a kept answer may be older.
            own = {candle.open_time_utc: candle for candle in candles}
            candles = [own.get(candle.open_time_utc, candle) for candle in extended[-LONG_BARS:]]
    else:
        candles = candles[-(28 if timeframe == "1M" else 204) :]

    book = snapshot.order_book
    costs = None
    if book is not None and book.bids and book.asks:
        if 0 < book.bids[0].price < book.asks[0].price:
            costs = compute_execution_realism(compute_liquidity_depth(book))
    no_spread = costs is None or costs["status"] != "OK"
    band = 0.002 if no_spread else round_trip_cost_frac
    if band is None:
        band = costs["round_trip_cost_frac"]

    request_price = snapshot.ticker.last_price if snapshot.ticker is not None else None
    if not request_price and not no_spread:
        request_price = (book.bids[0].price + book.asks[0].price) / 2

    return build_chances(
        request=SharesInput(
            timeframe=timeframe,
            request_time_ms=int(snapshot.as_of_utc.timestamp() * 1000),
            request_price=request_price,
            band=band,
            venue=snapshot.provider.upper(),
            pegged=f"{base_asset}USDT" in constants["pegged"],
            short_request=short_request,
            rows=_rows(candles),
            finer=finer,
        ),
        constants=constants,
        base_asset=base_asset,
        no_spread=no_spread,
        no_judgement=no_judgement,
        stale=stale,
        # The check looks at the ordinary request only: an older hole is not why it stopped.
        broken=any(
            later.open_time_utc != earlier.close_time_utc
            for earlier, later in zip(snapshot.candles, snapshot.candles[1:], strict=False)
        ),
    )


def _rows(candles: Sequence[MarketCandle]) -> list[ShareRow]:
    return [
        (
            int(candle.open_time_utc.timestamp() * 1000),
            candle.open,
            candle.high,
            candle.low,
            candle.close,
            candle.volume,
        )
        for candle in candles
    ]
