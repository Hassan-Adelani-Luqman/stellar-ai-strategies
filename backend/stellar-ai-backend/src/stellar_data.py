"""Market data from the public Stellar network (Horizon).

Every price, change and volume here comes from Horizon's record of DEX trades
against Circle's USDC. When a request fails or an asset has no trades in the
period, the asset is reported as unavailable: nothing is estimated or filled in.
"""
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone

import requests

log = logging.getLogger(__name__)

HORIZON_URL = "https://horizon.stellar.org"
REQUEST_TIMEOUT_SECONDS = 8
HOUR_MS = 3_600_000
DAY_MS = 24 * HOUR_MS
DAILY_HISTORY_DAYS = 90

# How long a successful Horizon response is reused by this instance.
# Failures are never cached, so the next request retries.
HOURLY_TTL_SECONDS = 60
DAILY_TTL_SECONDS = 15 * 60
LEDGER_TTL_SECONDS = 15

FETCH_FAILED_NOTE = "Horizon request failed. Try again shortly."


@dataclass(frozen=True)
class Asset:
    code: str
    name: str
    issuer: str | None  # None for native XLM
    stablecoin: bool = False


# Prices are quoted in this asset; its own price is 1 by definition.
USDC = Asset("USDC", "USD Coin (Circle)", "GA5ZSEJYB37JRC5AVCIA5MOP4RHTM335X2KGX3IHOJAPP5RE34K4KZVN", stablecoin=True)

# Issuers are the highest-rated issuer for each code on Stellar Expert.
MARKET_ASSETS = [
    Asset("XLM", "Stellar Lumens", None),
    Asset("EURC", "Euro Coin (Circle)", "GDHU6WRG4IEQXM5NZ4BMPKOXHW76MZM4Y2IEMFDVXBSDP6SJY4ITNPP2", stablecoin=True),
    Asset("yUSDC", "Ultra Stellar yUSDC", "GDGTVWSM4MGS4T7Z6W4RPWOCHE2I6RDFCIFZGS3DOA63LWQTRNZNTTFF", stablecoin=True),
    Asset("yXLM", "Ultra Stellar yXLM", "GARDNV3Q7YGT4AKSDF25LT32YSCCW4EV22Y2TV3I2PU2MMXJTEDL5T55"),
    Asset("AQUA", "Aquarius", "GBNZILSTVQZ4R7IKQDGHYGY2QXL5QOFJYQMXPKWRRM5PAV7Y4M67AQUA"),
    Asset("VELO", "Velo", "GDM4RQUQQUVSKQA7S6EM7XBZP3FCGH4Q7CL6TABQ7B2BEJ5ERARM2M5M"),
    Asset("LSP", "Lumenswap", "GAB7STHVD5BDH3EEYXPI3OM7PCS4V443PYB5FNT6CFGJVPDLMKDM24WK"),
    Asset("MOBI", "Mobius", "GA6HCMBLTZS5VYYBCATRBRZ3BZJMAFUDKYYF6AH6MVCMGWMRDNSWJPIH"),
]

# Everything a portfolio can hold: the quote asset plus the tracked assets.
SUPPORTED_ASSETS = {asset.code: asset for asset in [USDC, *MARKET_ASSETS]}


@dataclass(frozen=True)
class Candle:
    timestamp_ms: int  # start of the period
    open: float
    high: float
    low: float
    close: float
    usd_volume: float


class TTLCache:
    """Per-instance cache of successful results. Thread-safe, never caches errors."""

    def __init__(self):
        self._entries = {}
        self._lock = threading.Lock()

    def get_or_compute(self, key, ttl_seconds, compute):
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is not None and entry[0] > now:
                return entry[1]
        value = compute()
        with self._lock:
            self._entries[key] = (now + ttl_seconds, value)
        return value

    def clear(self):
        with self._lock:
            self._entries.clear()


cache = TTLCache()
_session = requests.Session()


def _asset_params(prefix, asset):
    if asset.issuer is None:
        return {f"{prefix}_asset_type": "native"}
    return {
        f"{prefix}_asset_type": "credit_alphanum4" if len(asset.code) <= 4 else "credit_alphanum12",
        f"{prefix}_asset_code": asset.code,
        f"{prefix}_asset_issuer": asset.issuer,
    }


def fetch_candles(asset, resolution_ms, count, now_ms=None):
    """Up to `count` USDC-priced candles for `asset`, oldest first, ending with
    the current (partial) period. Periods without trades have no candle."""
    if now_ms is None:
        now_ms = int(time.time() * 1000)
    end_ms = now_ms - now_ms % resolution_ms + resolution_ms
    params = {
        **_asset_params("base", asset),
        **_asset_params("counter", USDC),
        "resolution": resolution_ms,
        "start_time": end_ms - count * resolution_ms,
        "end_time": end_ms,
        "order": "asc",
        "limit": count,
    }
    response = _session.get(f"{HORIZON_URL}/trade_aggregations", params=params, timeout=REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()
    return [
        Candle(
            timestamp_ms=int(record["timestamp"]),
            open=float(record["open"]),
            high=float(record["high"]),
            low=float(record["low"]),
            close=float(record["close"]),
            usd_volume=float(record["counter_volume"]),
        )
        for record in response.json()["_embedded"]["records"]
    ]


def hourly_candles(asset):
    return cache.get_or_compute(
        ("hourly", asset.code), HOURLY_TTL_SECONDS, lambda: fetch_candles(asset, HOUR_MS, 24)
    )


def daily_candles(asset):
    return cache.get_or_compute(
        ("daily", asset.code), DAILY_TTL_SECONDS, lambda: fetch_candles(asset, DAY_MS, DAILY_HISTORY_DAYS)
    )


def describe(asset):
    return {"code": asset.code, "name": asset.name, "issuer": asset.issuer, "stablecoin": asset.stablecoin}


def _iso(timestamp_ms):
    return datetime.fromtimestamp(timestamp_ms / 1000, tz=timezone.utc).isoformat()


def market_summary(asset):
    """Price, 24h change and 24h USD volume from the last 24 hourly candles."""
    if asset == USDC:
        return {**describe(asset), "available": True, "price_usd": 1.0, "change_24h": 0.0,
                "volume_24h_usd": None, "note": "Quote currency: prices are in USDC."}
    try:
        candles = hourly_candles(asset)
    except (requests.RequestException, KeyError, ValueError):
        log.exception("Horizon request failed for %s", asset.code)
        return {**describe(asset), "available": False, "note": FETCH_FAILED_NOTE}
    if not candles:
        return {**describe(asset), "available": False, "note": "No trades against USDC in the last 24 hours."}
    first, last = candles[0], candles[-1]
    return {
        **describe(asset),
        "available": True,
        "price_usd": last.close,
        "change_24h": (last.close - first.open) / first.open,
        "volume_24h_usd": sum(c.usd_volume for c in candles),
        "last_trade_period": _iso(last.timestamp_ms),
    }


def network_status():
    def fetch():
        response = _session.get(
            f"{HORIZON_URL}/ledgers", params={"order": "desc", "limit": 1}, timeout=REQUEST_TIMEOUT_SECONDS
        )
        response.raise_for_status()
        ledger = response.json()["_embedded"]["records"][0]
        return {
            "available": True,
            "latest_ledger": ledger["sequence"],
            "closed_at": ledger["closed_at"],
            "operations": ledger["operation_count"],
            "successful_transactions": ledger["successful_transaction_count"],
            "base_fee_stroops": ledger["base_fee_in_stroops"],
        }

    try:
        return cache.get_or_compute(("ledger",), LEDGER_TTL_SECONDS, fetch)
    except (requests.RequestException, KeyError, IndexError, ValueError):
        log.exception("Horizon ledger request failed")
        return {"available": False, "note": FETCH_FAILED_NOTE}


_pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="horizon")


def parallel_map(function, items):
    """Run `function` over `items` concurrently (Horizon calls are I/O bound)."""
    return list(_pool.map(function, items))
