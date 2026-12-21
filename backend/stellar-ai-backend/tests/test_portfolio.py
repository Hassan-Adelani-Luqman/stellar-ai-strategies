import pytest

from src import portfolio


def holding(code, units, price, volatility=0.5, signal=None, stablecoin=False):
    return {"code": code, "units": units, "price_usd": price, "volatility": volatility,
            "signal": signal, "stablecoin": stablecoin}


def texts(result):
    return [observation["text"] for observation in result["observations"]]


def test_values_and_weights():
    result = portfolio.analyze(
        [holding("XLM", 1000, 0.1), holding("USDC", 300, 1.0, volatility=0.0, stablecoin=True)], "moderate"
    )
    assert result["total_value_usd"] == pytest.approx(400)
    assert [p["code"] for p in result["positions"]] == ["USDC", "XLM"]
    assert [p["weight"] for p in result["positions"]] == pytest.approx([0.75, 0.25])
    metrics = result["metrics"]
    assert metrics["stablecoin_share"] == pytest.approx(0.75)
    assert metrics["concentration_hhi"] == pytest.approx(0.75 ** 2 + 0.25 ** 2)
    assert metrics["effective_positions"] == pytest.approx(1 / 0.625)
    assert metrics["weighted_volatility_annualized"] == pytest.approx(0.125)


def test_flags_concentration_volatility_and_bearish_positions():
    result = portfolio.analyze(
        [holding("XLM", 900, 1.0, volatility=0.9, signal="bearish"), holding("AQUA", 100, 1.0, volatility=0.9)],
        "low",
    )
    assert "XLM is 90% of the portfolio's value." in texts(result)
    assert any("above the 25% used for a low risk tolerance" in t for t in texts(result))
    assert "XLM (90% of value) has a bearish trend signal." in texts(result)


def test_volatility_within_tolerance_is_informational():
    result = portfolio.analyze([holding("USDC", 10, 1.0, volatility=0.0, stablecoin=True)], "high")
    assert any("within the 80% used for a high risk tolerance" in t for t in texts(result))
    assert "The portfolio is entirely USDC." in texts(result)


def test_assets_without_a_price_are_excluded_and_reported():
    result = portfolio.analyze([holding("XLM", 100, 1.0), holding("MOBI", 5, None)], "moderate")
    assert result["total_value_usd"] == 100
    assert [p["code"] for p in result["positions"]] == ["XLM"]
    assert texts(result)[0] == "No current USDC price for MOBI, so they're left out of the totals."


def test_nothing_priced():
    result = portfolio.analyze([holding("MOBI", 5, None)], "moderate")
    assert result["total_value_usd"] == 0
    assert result["metrics"] is None


def test_unknown_volatility_is_left_out_of_the_average():
    result = portfolio.analyze([holding("XLM", 1, 1.0, volatility=0.6), holding("LSP", 1, 1.0, volatility=None)],
                               "moderate")
    assert result["metrics"]["weighted_volatility_annualized"] == pytest.approx(0.6)
