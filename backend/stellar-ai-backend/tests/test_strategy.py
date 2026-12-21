import math

import pytest

from conftest import NOW_MS, daily, zigzag
from src import strategy


def test_daily_closes_carries_prices_over_days_without_trades():
    closes, coverage = strategy.daily_closes(daily([1.0, 2.0, 3.0, 4.0], skip={1, 2}), NOW_MS)
    assert closes == [1.0, 1.0, 1.0, 4.0]
    assert coverage == 0.5


def test_daily_closes_extends_to_today():
    closes, coverage = strategy.daily_closes(daily([1.0, 2.0], last_day=NOW_MS // strategy.DAY_MS - 2), NOW_MS)
    assert closes == [1.0, 2.0, 2.0, 2.0]
    assert coverage == 0.5


def test_daily_closes_of_nothing():
    assert strategy.daily_closes([], NOW_MS) == ([], 0.0)


def test_sma():
    assert strategy.sma([1, 2, 3, 4], 2) == 3.5
    assert strategy.sma([1, 2], 3) is None


@pytest.mark.parametrize(
    ("closes", "expected"),
    [
        ([float(i) for i in range(1, 20)], 100.0),  # only gains
        ([float(i) for i in range(20, 1, -1)], 0.0),  # only losses
        ([5.0] * 20, 50.0),  # no movement
        ([10.0, 11.0] * 10, None),  # equal gains and losses: checked below
    ],
)
def test_rsi_extremes(closes, expected):
    if expected is None:
        assert strategy.rsi(closes) == pytest.approx(50, abs=5)
    else:
        assert strategy.rsi(closes) == pytest.approx(expected)


def test_rsi_needs_period_plus_one_closes():
    assert strategy.rsi([1.0] * strategy.RSI_PERIOD) is None


def test_momentum():
    assert strategy.momentum([100.0, 50.0, 110.0], 2) == pytest.approx(0.10)
    assert strategy.momentum([1.0, 2.0], 2) is None


def test_volatility_of_a_flat_price_is_zero():
    assert strategy.annualized_volatility([2.0] * 31) == 0.0


def test_volatility_scales_daily_moves_to_a_year():
    closes = zigzag(1.0, 0.01, 0.01, 31)
    daily_returns = [math.log(b / a) for a, b in zip(closes, closes[1:])]
    expected = (sum((r - sum(daily_returns) / 30) ** 2 for r in daily_returns) / 29) ** 0.5 * math.sqrt(365)
    assert strategy.annualized_volatility(closes) == pytest.approx(expected)


def test_volatility_needs_enough_history():
    assert strategy.annualized_volatility([1.0] * 10) is None


def votes(result):
    return {rule["rule"]: rule["vote"] for rule in result["rules"]}


def test_choppy_uptrend_is_bullish():
    result = strategy.evaluate(daily(zigzag(1.0, 0.03, 0.02, 60)), NOW_MS)
    assert votes(result) == {"Trend": 1, "Momentum": 1, "RSI": 0}
    assert result["signal"] == "bullish"
    assert result["score"] == 2


def test_choppy_downtrend_is_bearish():
    result = strategy.evaluate(daily(zigzag(1.0, 0.02, 0.03, 60)), NOW_MS)
    assert votes(result) == {"Trend": -1, "Momentum": -1, "RSI": 0}
    assert result["signal"] == "bearish"


def test_straight_rally_is_overbought_so_only_neutral():
    closes = [1.01 ** i for i in range(60)]
    result = strategy.evaluate(daily(closes), NOW_MS)
    assert votes(result) == {"Trend": 1, "Momentum": 1, "RSI": -1}
    assert result["signal"] == "neutral"


def test_every_rule_explains_itself():
    result = strategy.evaluate(daily(zigzag(1.0, 0.03, 0.02, 60)), NOW_MS)
    assert all(rule["detail"] for rule in result["rules"])
    assert result["indicators"]["price_usd"] == pytest.approx(zigzag(1.0, 0.03, 0.02, 60)[-1])


def test_no_signal_with_short_history():
    result = strategy.evaluate(daily([1.0] * 20), NOW_MS)
    assert result["signal"] is None
    assert "20 days" in result["note"]


def test_no_signal_when_rarely_traded():
    result = strategy.evaluate(daily([1.0] * 60, skip=set(range(1, 60, 2))), NOW_MS)
    assert result["signal"] is None
    assert "Traded on only 50% of days" in result["note"]


def test_no_signal_when_volume_is_tiny():
    result = strategy.evaluate(daily(zigzag(1.0, 0.03, 0.02, 60), volume=5.0), NOW_MS)
    assert result["signal"] is None
    assert "Median daily volume is $5" in result["note"]
