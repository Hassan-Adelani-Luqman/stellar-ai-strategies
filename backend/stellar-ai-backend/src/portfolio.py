"""Portfolio analysis from live prices and real price history.

It describes the portfolio (value, concentration, volatility, current trend
signals) and compares its volatility with the stated risk tolerance. It does
not project returns.
"""

# Annualized volatility each risk tolerance is comfortable with. For scale,
# XLM has typically run at 50-90% a year and USDC at close to 0%.
VOLATILITY_COMFORT = {"low": 0.25, "moderate": 0.50, "high": 0.80}
CONCENTRATION_LIMIT = 0.5  # one position above this share of value is flagged
SIGNAL_WEIGHT_THRESHOLD = 0.10  # bearish positions at least this large are flagged


def analyze(holdings, risk_tolerance):
    """`holdings`: dicts with code, units, stablecoin, price_usd, volatility and
    signal (price, volatility and signal may be None when unknown)."""
    priced = [h for h in holdings if h["price_usd"] is not None and h["units"] > 0]
    unpriced = [h["code"] for h in holdings if h["price_usd"] is None and h["units"] > 0]
    total = sum(h["units"] * h["price_usd"] for h in priced)

    positions = []
    for h in priced:
        value = h["units"] * h["price_usd"]
        positions.append({
            "code": h["code"],
            "units": h["units"],
            "price_usd": h["price_usd"],
            "value_usd": value,
            "weight": value / total if total else 0.0,
            "stablecoin": h["stablecoin"],
            "volatility_30d_annualized": h["volatility"],
            "signal": h["signal"],
        })
    positions.sort(key=lambda p: p["value_usd"], reverse=True)

    observations = []
    if unpriced:
        observations.append({
            "level": "attention",
            "text": f"No current USDC price for {', '.join(unpriced)}, so they're left out of the totals.",
        })
    if total <= 0:
        return {"total_value_usd": 0.0, "positions": positions, "metrics": None, "observations": observations,
                "risk_tolerance": risk_tolerance}

    hhi = sum(p["weight"] ** 2 for p in positions)
    stablecoin_share = sum(p["weight"] for p in positions if p["stablecoin"])
    with_volatility = [p for p in positions if p["volatility_30d_annualized"] is not None]
    covered_weight = sum(p["weight"] for p in with_volatility)
    weighted_volatility = (
        sum(p["weight"] * p["volatility_30d_annualized"] for p in with_volatility) / covered_weight
        if covered_weight else None
    )
    largest = positions[0]

    if largest["weight"] > CONCENTRATION_LIMIT and len(positions) > 1:
        observations.append({"level": "attention",
                             "text": f"{largest['code']} is {largest['weight']:.0%} of the portfolio's value."})
    elif len(positions) == 1:
        observations.append({"level": "attention", "text": f"The portfolio is entirely {largest['code']}."})

    observations.append({"level": "info",
                         "text": f"Stablecoins make up {stablecoin_share:.0%} of the value."})

    comfort = VOLATILITY_COMFORT[risk_tolerance]
    if weighted_volatility is not None:
        if weighted_volatility > comfort:
            observations.append({
                "level": "attention",
                "text": f"Weighted average volatility is {weighted_volatility:.0%} a year, above the "
                        f"{comfort:.0%} used for a {risk_tolerance} risk tolerance.",
            })
        else:
            observations.append({
                "level": "info",
                "text": f"Weighted average volatility is {weighted_volatility:.0%} a year, within the "
                        f"{comfort:.0%} used for a {risk_tolerance} risk tolerance.",
            })

    for p in positions:
        if p["signal"] == "bearish" and p["weight"] >= SIGNAL_WEIGHT_THRESHOLD:
            observations.append({"level": "attention",
                                 "text": f"{p['code']} ({p['weight']:.0%} of value) has a bearish trend signal."})

    return {
        "total_value_usd": total,
        "positions": positions,
        "risk_tolerance": risk_tolerance,
        "metrics": {
            "largest_position": {"code": largest["code"], "weight": largest["weight"]},
            "concentration_hhi": hhi,
            "effective_positions": 1 / hhi,
            "stablecoin_share": stablecoin_share,
            "weighted_volatility_annualized": weighted_volatility,
            "volatility_comfort": comfort,
        },
        "observations": observations,
    }
