"""Rule-based trend signals from daily closing prices.

This is plain technical analysis, not a trained model and not a forecast.
Three rules each vote +1 (bullish), -1 (bearish) or 0, and the signal is the
balance of the votes. Every value is computed from real trade history.
"""
import math
import statistics

DAY_MS = 86_400_000
MIN_HISTORY_DAYS = 31  # the 30-day average needs 30 closes, plus today
MIN_TRADING_COVERAGE = 0.8  # share of days in the series with at least one trade
TREND_BAND = 0.01  # 7-day average within ±1% of the 30-day average counts as flat
MOMENTUM_DAYS = 14
MOMENTUM_BAND = 0.05  # a 14-day move within ±5% counts as flat
RSI_PERIOD = 14
RSI_OVERBOUGHT = 70
RSI_OVERSOLD = 30
VOLATILITY_DAYS = 30
LIQUIDITY_DAYS = 30
MIN_MEDIAN_DAILY_VOLUME_USD = 100  # below this, prices come from a handful of tiny trades
MAX_SCORE = 3


def daily_closes(candles, now_ms):
    """One close per day from the first trading day to today.

    Horizon has no candle for a day without trades, so the previous close is
    carried forward over gaps. Returns (closes, coverage), where coverage is
    the share of days that had trades.
    """
    if not candles:
        return [], 0.0
    close_by_day = {candle.timestamp_ms // DAY_MS: candle.close for candle in candles}
    first_day = min(close_by_day)
    last_day = max(max(close_by_day), now_ms // DAY_MS)
    closes = []
    price = None
    for day in range(first_day, last_day + 1):
        price = close_by_day.get(day, price)
        closes.append(price)
    return closes, len(close_by_day) / len(closes)


def median_daily_volume(candles, now_ms, days=LIQUIDITY_DAYS):
    """Median USD volume per day over the last `days` days (days without trades count as 0)."""
    today = now_ms // DAY_MS
    volume_by_day = {candle.timestamp_ms // DAY_MS: candle.usd_volume for candle in candles}
    return statistics.median(volume_by_day.get(day, 0.0) for day in range(today - days + 1, today + 1))


def sma(values, period):
    if len(values) < period:
        return None
    return sum(values[-period:]) / period


def rsi(closes, period=RSI_PERIOD):
    """Relative Strength Index with Wilder's smoothing."""
    if len(closes) < period + 1:
        return None
    changes = [later - earlier for earlier, later in zip(closes, closes[1:])]
    gains = [max(change, 0.0) for change in changes]
    losses = [max(-change, 0.0) for change in changes]
    average_gain = sum(gains[:period]) / period
    average_loss = sum(losses[:period]) / period
    for gain, loss in zip(gains[period:], losses[period:]):
        average_gain = (average_gain * (period - 1) + gain) / period
        average_loss = (average_loss * (period - 1) + loss) / period
    if average_loss == 0:
        return 100.0 if average_gain > 0 else 50.0
    return 100 - 100 / (1 + average_gain / average_loss)


def momentum(closes, days):
    if len(closes) <= days or closes[-1 - days] <= 0:
        return None
    return closes[-1] / closes[-1 - days] - 1


def annualized_volatility(closes, days=VOLATILITY_DAYS):
    """Standard deviation of daily log returns over `days`, scaled to a year
    (Stellar markets trade every day, hence 365)."""
    window = closes[-(days + 1):]
    if len(window) < days + 1 or min(window) <= 0:
        return None
    returns = [math.log(later / earlier) for earlier, later in zip(window, window[1:])]
    return statistics.stdev(returns) * math.sqrt(365)


def _trend_rule(sma_7, sma_30):
    gap = sma_7 / sma_30 - 1
    if gap > TREND_BAND:
        return 1, f"7-day average is {gap:.1%} above the 30-day average (uptrend)."
    if gap < -TREND_BAND:
        return -1, f"7-day average is {-gap:.1%} below the 30-day average (downtrend)."
    return 0, f"7-day and 30-day averages are within {TREND_BAND:.0%} of each other (no clear trend)."


def _momentum_rule(change):
    if change > MOMENTUM_BAND:
        return 1, f"Price is up {change:.1%} over {MOMENTUM_DAYS} days."
    if change < -MOMENTUM_BAND:
        return -1, f"Price is down {-change:.1%} over {MOMENTUM_DAYS} days."
    return 0, f"Price moved {change:+.1%} over {MOMENTUM_DAYS} days (within ±{MOMENTUM_BAND:.0%})."


def _rsi_rule(value):
    if value > RSI_OVERBOUGHT:
        return -1, f"RSI {value:.0f} is above {RSI_OVERBOUGHT}: overbought, often followed by a pullback."
    if value < RSI_OVERSOLD:
        return 1, f"RSI {value:.0f} is below {RSI_OVERSOLD}: oversold, often followed by a rebound."
    return 0, f"RSI {value:.0f} is between {RSI_OVERSOLD} and {RSI_OVERBOUGHT} (neutral)."


def evaluate(candles, now_ms):
    """Signal for one asset from its daily candles, with the reasoning behind it."""
    closes, coverage = daily_closes(candles, now_ms)
    history = {"days_of_history": len(closes), "trading_day_coverage": round(coverage, 3)}
    if len(closes) < MIN_HISTORY_DAYS:
        return {"signal": None, **history,
                "note": f"Only {len(closes)} days of trading history; at least {MIN_HISTORY_DAYS} are needed."}
    if coverage < MIN_TRADING_COVERAGE:
        return {"signal": None, **history,
                "note": f"Traded on only {coverage:.0%} of days, too thin for trend signals."}
    liquidity = median_daily_volume(candles, now_ms)
    history["median_daily_volume_usd"] = liquidity
    if liquidity < MIN_MEDIAN_DAILY_VOLUME_USD:
        return {"signal": None, **history,
                "note": f"Median daily volume is ${liquidity:,.0f}, below ${MIN_MEDIAN_DAILY_VOLUME_USD}: "
                        "too few trades for a meaningful trend."}
    if min(closes) <= 0:
        return {"signal": None, **history, "note": "Trade history contains a zero price."}

    indicators = {
        "price_usd": closes[-1],
        "sma_7": sma(closes, 7),
        "sma_30": sma(closes, 30),
        "rsi_14": rsi(closes),
        "momentum_14d": momentum(closes, MOMENTUM_DAYS),
        "volatility_30d_annualized": annualized_volatility(closes),
    }
    rules = []
    for name, (vote, detail) in (
        ("Trend", _trend_rule(indicators["sma_7"], indicators["sma_30"])),
        ("Momentum", _momentum_rule(indicators["momentum_14d"])),
        ("RSI", _rsi_rule(indicators["rsi_14"])),
    ):
        rules.append({"rule": name, "vote": vote, "detail": detail})

    score = sum(rule["vote"] for rule in rules)
    if score >= 2:
        signal = "bullish"
    elif score <= -2:
        signal = "bearish"
    else:
        signal = "neutral"
    return {"signal": signal, "score": score, "max_score": MAX_SCORE, "rules": rules,
            "indicators": indicators, **history}
