"""Check two stateless answers from the recorded release. Only status fields leave this process."""

import argparse
import hashlib
import json
import logging
import math
import os
import re
import signal
import subprocess
import sys
import time
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Lock
from unittest.mock import patch

import httpx

EXPIRY = "UCPE_WRITER_TOKEN_EXPIRES_UTC"
DENIED = re.compile("SUPABASE|KEY|TOKEN|SECRET|HASH|DATABASE|PASSWORD", re.I)
BUILD = "https://beny053-ultimate-crypto-probability-engine.hf.space/v1/build-info"
BINANCE = "data-api.binance.vision"
OKX = "www.okx.com"
PROBES = (
    f"https://{BINANCE}/api/v3/klines?symbol=AVAXUSDT&interval=4h&limit=1",
    f"https://{OKX}/api/v5/market/candles?instId=AVAX-USDT&bar=4H&limit=1",
)


def token_status(value, now):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}Z", value):
        return "DATE_MISSING", None
    try:
        remaining = datetime.strptime(value, "%Y-%m-%dT%H:%MZ").replace(tzinfo=UTC) - now
    except ValueError:
        return "DATE_MISSING", None
    return ("RENEW" if remaining <= timedelta(days=7) else "OK"), remaining.days


def new_names(symbols, path):
    if not symbols:
        return None, []
    try:
        known = json.loads(path.read_text(encoding="utf-8"))
        digests = known["digests"]
        if (
            not isinstance(digests, list)
            or type(known["count"]) is not int
            or known["count"] != len(digests)
            or len(digests) != len(set(digests))
            or not all(re.fullmatch("[a-f0-9]{16}", d) for d in digests)
        ):
            return None, []
        names = {s.removesuffix("/USDT").upper() for s in symbols if s.endswith("/USDT")}
        if not names or not all(n.isalnum() and len(n) <= 40 for n in names):
            return None, []
        recorded = set(digests)
        added = sorted(
            n for n in names if hashlib.sha256(n.encode()).hexdigest()[:16] not in recorded
        )
        return len(added), added[:20]
    except (OSError, TypeError, ValueError, KeyError, AttributeError):
        return None, []


def check_request(request):
    url = request.url
    if (
        request.method != "GET"
        or url.scheme != "https"
        or url.host not in (BINANCE, OKX)
        or url.port is not None
        or url.userinfo
        or request.headers.get("host") != url.host
    ):
        raise ValueError
    for key, value in url.params.multi_items():
        if re.search("BTC|ETH", value, re.I):
            raise ValueError
        if key.lower() in ("symbol", "instid") and value not in (
            "AVAXUSDT",
            "AVAX-USDT",
            "PAXGUSDT",
            "PAXG-USDT",
        ):
            raise ValueError


@contextmanager
def measure_exchange(http_client, drill):
    """Guard every hop, including redirects. Count decoded chunks before the app checks its cap."""
    largest = []
    lock = Lock()
    send = httpx.Client._send_single_request

    def guarded(client, request):
        check_request(request)
        response = send(client, request)
        chunks = response.iter_bytes

        def measured(*args, **kwargs):
            size = 0
            try:
                for chunk in chunks(*args, **kwargs):
                    size += len(chunk)
                    yield chunk
            finally:
                with lock:
                    largest.append(100 * size // http_client.MAX_RESPONSE_BYTES)

        response.iter_bytes = measured
        return response

    async def guard_async(client, request):
        # The released adapters are synchronous. Fail closed on an unmeasured new path.
        raise ValueError

    limit = 1 if drill else http_client.MAX_RESPONSE_BYTES
    with (
        patch.object(http_client, "MAX_RESPONSE_BYTES", limit),
        patch.object(httpx.Client, "_send_single_request", guarded),
        patch.object(httpx.AsyncClient, "_send_single_request", guard_async),
    ):
        yield largest


def read_release(client):
    for attempt in range(3):
        if attempt:
            time.sleep(20)
        try:
            release = client.get(BUILD).raise_for_status().json()["release_id"]
            if isinstance(release, str) and release.strip():
                return release
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            pass
    return None


def probe(client, url):
    for _ in range(3):
        try:
            request = client.build_request("GET", url)
            check_request(request)
            data = client.send(request).raise_for_status().json()
            if request.url.host == OKX:
                if data["code"] != "0":
                    continue
                data = data["data"]
            if not isinstance(data, list) or not data or not isinstance(data[0], list):
                continue
            row = data[0]
            if (
                len(row) >= 6
                and int(row[0]) > 0
                and all(math.isfinite(float(v)) and float(v) > 0 for v in row[1:5])
            ):
                return True
        except (httpx.HTTPError, ValueError, KeyError, TypeError, OverflowError):
            pass
    return False


def answer_codes(symbol, payload):
    codes = []
    line = payload.get("risk_line") or {}
    status, reason = line.get("status"), line.get("reason")
    if symbol == "AVAX" and status != "AVAILABLE":
        if reason == "VENUE_NOT_BINANCE":
            codes.append("AVAX_NO_BINANCE_PRICE")
        elif isinstance(reason, str) and re.fullmatch("[A-Z_]{1,48}", reason):
            codes.append("AVAX_NO_LINE_" + reason)
        else:
            codes.append("AVAX_NO_LINE_UNKNOWN")
    if symbol == "PAXG" and (status != "UNAVAILABLE" or reason != "PEGGED_COIN"):
        codes.append("PAXG_NOT_REFUSED")
    if (payload.get("decision_brief") or {}).get("action") != "NO_TRADE":
        codes.append("ACTION_NOT_NO_TRADE")
    return codes


def analyze(service, request, settings, store):
    # This process runs one analysis at a time. An exception can precede the return of its ID.
    before = set(service._PENDING_PREDICTION_ROWS)
    payload = {}
    try:
        payload = service.analyze_request(
            request,
            settings=settings,
            run_store=store,
            persistence_status="STATELESS",
            prediction_origin="USER_REQUESTED",
        )
        return answer_codes(request.symbol, payload)
    except Exception as exc:
        return [f"{request.symbol}_ERROR_{type(exc).__name__}"]
    finally:
        if not payload:
            for run_id in set(service._PENDING_PREDICTION_ROWS) - before:
                service._pop_prediction_persistence({"run_id": run_id})
        else:
            service._pop_prediction_persistence(payload)


def answers(tree, drill):
    source = (tree / "src").resolve()
    sys.path.insert(0, str(source))
    import crypto_probability_engine

    if not Path(crypto_probability_engine.__file__).resolve().is_relative_to(source):
        raise ImportError
    from crypto_probability_engine.adapters import http_client, provider_selection
    from crypto_probability_engine.adapters.public_market import (
        BinancePublicAdapter,
        OkxPublicAdapter,
    )
    from crypto_probability_engine.adapters.symbol_universe import clear_symbol_universe_cache
    from crypto_probability_engine.api import analysis_service as service
    from crypto_probability_engine.api.schemas import AnalysisRequest
    from crypto_probability_engine.config.settings import Settings
    from crypto_probability_engine.persistence.run_store import InMemoryRunStore

    settings = Settings(data_mode="live")
    requests = [
        AnalysisRequest(symbol=s, timeframe="4H", analysis_mode="METRICS_ONLY")
        for s in ("AVAX", "PAXG")
    ]
    symbols = None
    with measure_exchange(http_client, drill) as sizes:
        for attempt in range(2):
            if attempt:
                time.sleep(90)
                provider_selection.clear_provider_cache()
                clear_symbol_universe_cache()
            failures = {}
            for request in requests:
                codes = analyze(service, request, settings, InMemoryRunStore())
                if codes:
                    failures[request.symbol] = codes
            if not failures:
                break
            requests = [req for req in requests if req.symbol in failures]
        for adapter in (BinancePublicAdapter, OkxPublicAdapter):
            try:
                universe = adapter(settings=settings).fetch_symbol_universe()
                if adapter is BinancePublicAdapter:
                    symbols = universe.symbols
            except Exception:
                # An unreadable registry is not evidence of zero new names.
                continue
    codes = dict.fromkeys(code for group in failures.values() for code in group)
    return list(codes), max(sizes, default=None), symbols


def evaluate(args, client):
    baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    tree = args.released_tree.resolve()
    head = (
        subprocess.check_output(
            ["git", "-C", str(tree), "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, timeout=5
        )
        .decode()
        .strip()
    )
    if not re.fullmatch("[0-9a-f]{40}", head) or head != baseline["hf_main_sha"]:
        raise ValueError
    expected = baseline["release_id"]
    if not re.fullmatch("[A-Za-z0-9_-]{1,100}", expected):
        raise ValueError
    release = read_release(client)
    percent = symbols = None
    if release is None:
        verdict, codes = "OUTAGE", ["APP_UNREACHABLE"]
    elif release != expected:
        verdict, codes = "DEFECT", ["RELEASE_NOT_RECORDED"]
    else:
        codes, percent, symbols = answers(tree, args.drill)
        verdict = "OK"
        if codes:
            healthy = [probe(client, url) for url in PROBES]
            verdict = "DEFECT" if all(healthy) else "OUTAGE"
    count, names = new_names(symbols, args.known)
    token, days = token_status(os.environ.get(EXPIRY, ""), datetime.now(UTC))
    return {
        "result": verdict,
        "codes": codes,
        "size": None if percent is None else ("NEAR_LIMIT" if percent >= 80 else "OK"),
        "percent": percent,
        "new_names": count,
        "names": names,
        "token": token,
        "days": days,
        "release": expected if release == expected else ("UNRECORDED" if release else "UNKNOWN"),
        "drill": args.drill,
    }


def lines(data):
    def show(key):
        return data[key] if data[key] is not None else "UNKNOWN"

    yield f"RESULT={data['result']} codes={','.join(data['codes'])}"
    yield f"SIZE={show('size')} percent={show('percent')}"
    yield f"NEW_NAMES={show('new_names')} names={','.join(data['names'])}"
    yield f"TOKEN={data['token']} days={show('days')}"
    yield f"RELEASE={data['release']}"


def main(argv=None, *, transport=None):
    parser = argparse.ArgumentParser(allow_abbrev=False)
    for flag in ("baseline", "released-tree", "known", "out"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--drill", choices=["provider"])
    args = parser.parse_args(argv)
    prefix = "DRILL " if args.drill else ""
    previous = logging.root.manager.disable
    logging.disable()
    try:
        if any(name != EXPIRY and DENIED.search(name) for name in os.environ):
            raise ValueError
        if args.out.exists():
            raise FileExistsError
        with (
            open(os.devnull, "w") as sink,
            redirect_stdout(sink),
            redirect_stderr(sink),
            patch.dict(os.environ, UCPE_DATA_MODE="live"),
            patch.object(sys, "path", sys.path.copy()),
            httpx.Client(timeout=5, transport=transport, trust_env=False) as client,
        ):
            data = evaluate(args, client)
        with args.out.open("x", encoding="utf-8") as out:
            print(json.dumps(data, sort_keys=True), file=out)
        for line in lines(data):
            print(prefix + line)
        return 0
    except Exception as exc:
        print(prefix + "WIRING_ERROR=" + type(exc).__name__)
        return 2
    finally:
        logging.disable(previous)


if __name__ == "__main__":
    # An HTTP timeout alone cannot bound a slow trickle or a blocked provider thread at shutdown.
    signal.signal(signal.SIGALRM, lambda *_: os._exit(2))
    signal.alarm(350)
    raise SystemExit(main())
