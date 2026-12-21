import logging
import math
import time
from datetime import datetime, timezone
from functools import partial

import requests
from flask import Blueprint, abort, jsonify, request

from src import portfolio, strategy
from src.stellar_data import (
    DAILY_HISTORY_DAYS, FETCH_FAILED_NOTE, MARKET_ASSETS, SUPPORTED_ASSETS, USDC, daily_candles, describe,
    market_summary, network_status, parallel_map,
)

log = logging.getLogger(__name__)
api_bp = Blueprint("api", __name__)

DISCLAIMER = (
    "Rule-based technical signals computed from public Stellar DEX trades. "
    "They describe recent price behaviour; they are not predictions or financial advice."
)
MAX_HOLDINGS = len(SUPPORTED_ASSETS)


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _cacheable(payload, failed, cdn_seconds):
    """JSON response the Vercel CDN may share for `cdn_seconds`, unless a
    Horizon call failed, so a failure is not served to everyone."""
    response = jsonify(payload)
    if failed:
        response.headers["Cache-Control"] = "no-store"
    else:
        response.headers["Cache-Control"] = (
            f"public, max-age=0, s-maxage={cdn_seconds}, stale-while-revalidate={cdn_seconds * 5}"
        )
    return response


def asset_signal(asset, now_ms):
    """Trend signal and 30-day volatility for one asset."""
    if asset == USDC:
        return {**describe(asset), "signal": None, "note": "Quote currency: prices are in USDC.",
                "volatility_30d_annualized": 0.0}
    try:
        candles = daily_candles(asset)
    except (requests.RequestException, KeyError, ValueError):
        log.exception("Horizon daily history request failed for %s", asset.code)
        return {**describe(asset), "signal": None, "note": FETCH_FAILED_NOTE,
                "volatility_30d_annualized": None, "failed": True}

    evaluation = strategy.evaluate(candles, now_ms)
    closes, _ = strategy.daily_closes(candles, now_ms)
    volatility = strategy.annualized_volatility(closes) if closes and min(closes) > 0 else None
    if asset.stablecoin:
        evaluation = {
            "signal": None,
            "note": "Pegged to a fiat currency, so trend signals don't apply.",
            "days_of_history": evaluation["days_of_history"],
            "trading_day_coverage": evaluation["trading_day_coverage"],
            "median_daily_volume_usd": evaluation.get("median_daily_volume_usd"),
        }
    return {**describe(asset), **evaluation, "volatility_30d_annualized": volatility}


@api_bp.get("/health")
def health():
    response = jsonify({"status": "ok", "timestamp": _now_iso()})
    response.headers["Cache-Control"] = "no-store"
    return response


@api_bp.get("/assets")
def assets():
    return _cacheable({"quote": USDC.code, "assets": [describe(a) for a in SUPPORTED_ASSETS.values()]},
                      failed=False, cdn_seconds=3600)


@api_bp.get("/market-data")
def market_data():
    jobs = [network_status, *(partial(market_summary, asset) for asset in MARKET_ASSETS)]
    network, *summaries = parallel_map(lambda job: job(), jobs)
    failed = not network["available"] or any(s.get("note") == FETCH_FAILED_NOTE for s in summaries)
    return _cacheable({
        "quote": USDC.code,
        "source": "Stellar Horizon trade aggregations (DEX trades against Circle USDC)",
        "network": network,
        "assets": summaries,
        "generated_at": _now_iso(),
    }, failed=failed, cdn_seconds=60)


@api_bp.get("/signals")
def signals():
    now_ms = int(time.time() * 1000)
    results = parallel_map(lambda asset: asset_signal(asset, now_ms), MARKET_ASSETS)
    failed = any(r.pop("failed", False) for r in results)
    return _cacheable({
        "method": {
            "summary": "Three rules each vote bullish (+1), bearish (-1) or neutral (0). "
                       "A net score of +2 or more is bullish, -2 or less is bearish, anything else is neutral.",
            "rules": [
                f"Trend: 7-day vs 30-day average of daily closes (flat within ±{strategy.TREND_BAND:.0%}).",
                f"Momentum: price change over {strategy.MOMENTUM_DAYS} days "
                f"(flat within ±{strategy.MOMENTUM_BAND:.0%}).",
                f"RSI ({strategy.RSI_PERIOD}-day): above {strategy.RSI_OVERBOUGHT} votes bearish, "
                f"below {strategy.RSI_OVERSOLD} votes bullish.",
            ],
            "requirements": f"At least {strategy.MIN_HISTORY_DAYS} days of history, trades on "
                            f"{strategy.MIN_TRADING_COVERAGE:.0%} of days and a median daily volume of "
                            f"${strategy.MIN_MEDIAN_DAILY_VOLUME_USD} or more.",
            "data": f"Daily closes against USDC over the last {DAILY_HISTORY_DAYS} days from Horizon.",
        },
        "disclaimer": DISCLAIMER,
        "signals": results,
        "generated_at": _now_iso(),
    }, failed=failed, cdn_seconds=600)


def _parse_portfolio_request():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        abort(400, description="Send a JSON object with a 'holdings' field.")

    risk_tolerance = body.get("risk_tolerance", "moderate")
    if risk_tolerance not in portfolio.VOLATILITY_COMFORT:
        abort(400, description=f"risk_tolerance must be one of: {', '.join(portfolio.VOLATILITY_COMFORT)}.")

    holdings = body.get("holdings")
    if not isinstance(holdings, dict) or not holdings:
        abort(400, description='holdings must map asset codes to amounts, for example {"XLM": 1000}.')
    if len(holdings) > MAX_HOLDINGS:
        abort(400, description=f"At most {MAX_HOLDINGS} holdings are supported.")

    parsed = {}
    for code, units in holdings.items():
        if code not in SUPPORTED_ASSETS:
            abort(400, description=f"Unsupported asset '{code}'. Supported: {', '.join(SUPPORTED_ASSETS)}.")
        if isinstance(units, bool) or not isinstance(units, (int, float)) or not math.isfinite(units) or units < 0:
            abort(400, description=f"The amount for {code} must be a number of zero or more.")
        parsed[code] = float(units)
    if not any(parsed.values()):
        abort(400, description="Enter an amount above zero for at least one asset.")
    return parsed, risk_tolerance


@api_bp.post("/portfolio-analysis")
def portfolio_analysis():
    units_by_code, risk_tolerance = _parse_portfolio_request()
    held = [SUPPORTED_ASSETS[code] for code, units in units_by_code.items() if units > 0]
    now_ms = int(time.time() * 1000)
    summaries = parallel_map(market_summary, held)
    signal_results = parallel_map(lambda asset: asset_signal(asset, now_ms), held)

    holdings = []
    for asset, summary, signal_result in zip(held, summaries, signal_results):
        holdings.append({
            "code": asset.code,
            "units": units_by_code[asset.code],
            "stablecoin": asset.stablecoin,
            "price_usd": summary.get("price_usd") if summary["available"] else None,
            "volatility": signal_result.get("volatility_30d_annualized"),
            "signal": signal_result.get("signal"),
        })
    result = portfolio.analyze(holdings, risk_tolerance)
    response = jsonify({**result, "disclaimer": DISCLAIMER, "generated_at": _now_iso()})
    response.headers["Cache-Control"] = "no-store"
    return response
