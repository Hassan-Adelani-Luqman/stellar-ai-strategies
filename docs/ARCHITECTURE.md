# Architecture

## Request flow

```
Browser ──/──────────► Vercel service "stellar-strategies-frontend"  (static Vite build)
        └─/api/ai/*──► Vercel service "stellar-strategies-backend"   (Flask function)
                              │  parallel requests, cached per instance
                              ▼
                       horizon.stellar.org
                       /trade_aggregations, /ledgers
```

Routing lives in `vercel.json`. The backend receives the full path (`/api/ai/...`), which is why its blueprint is mounted at `/api/ai`. Only `/api/ai/*` is public; nothing else on the backend is reachable.

The backend keeps no state between requests. Each response is built from Horizon data.

## Data

All prices are in USDC (Circle, `GA5ZSEJY…KZVN`). The tracked assets and their issuers are listed in `backend/stellar-strategies-backend/src/stellar_data.py`. Each issuer is the highest-rated one for that code on Stellar Expert, and a test checks that every issuer is a valid Stellar account ID.

| Figure | How it's computed |
| --- | --- |
| Price | Close of the latest hourly trade aggregation against USDC |
| 24h change | Latest close vs the open of the first hourly bucket in the last 24 hours |
| 24h volume | Sum of USDC volume across those hourly buckets |
| Daily history | Up to 90 daily trade aggregations; days without trades carry the previous close forward |

If Horizon has no trades for an asset in the window, the asset is reported as unavailable with a reason. If a request fails, the response says so and isn't cached. The backend never substitutes an estimated value.

### Horizon servers and caching

- **Horizon servers:** requests go to the servers in `HORIZON_URLS` in order (default: SDF's public `https://horizon.stellar.org`, which allows about 3,600 requests per hour per IP; Vercel functions can share outbound IPs). A connection error, timeout, 5xx or 429 moves on to the next server. A server that answers 429 is skipped for its `Retry-After` time, at most 60 seconds, so a rate-limited server isn't hit again while it recovers. Other 4xx errors aren't retried, because every server would give the same answer. Only server hosts are logged, since a provider URL can carry an API key.
- **Per instance:** successful Horizon responses are reused for 60 seconds (hourly data), 15 minutes (daily data) and 15 seconds (ledger). Failures aren't cached.
- **CDN:** `/market-data` and `/signals` send `s-maxage` headers (60 seconds and 10 minutes), so Vercel's edge serves repeat requests across all instances. Responses that include a failed Horizon call are sent with `no-store`.

## Signals

`src/strategy.py` turns daily closes into a signal. It's technical analysis, not a trained model, and it makes no forecast.

Three rules each vote +1, −1 or 0:

| Rule | Bullish (+1) | Bearish (−1) | Otherwise |
| --- | --- | --- | --- |
| Trend | 7-day average more than 1% above the 30-day average | more than 1% below | 0 |
| Momentum | price up more than 5% over 14 days | down more than 5% | 0 |
| RSI (14-day, Wilder) | below 30 (oversold) | above 70 (overbought) | 0 |

A net score of +2 or more is **bullish**, −2 or less is **bearish**, and anything else is **neutral**. A steady rally therefore reads as neutral, because the trend and momentum votes are cancelled by an overbought RSI.

No signal is given when:

- the asset is a stablecoin (EURC, yUSDC), since trend signals don't apply to pegged assets;
- there are fewer than 31 days of history;
- it traded on fewer than 80% of days;
- its median daily volume over 30 days is under $100. Prices set by a few tiny trades aren't a trend.

The thresholds are constants at the top of `strategy.py`.

## Portfolio analysis

`src/portfolio.py` values each holding at its current price and reports:

- each position's share of value;
- concentration (Herfindahl index, and the equivalent number of equal positions);
- stablecoin share;
- weighted average volatility (30-day, annualized). This ignores correlation between assets, so it overstates the volatility of a diversified portfolio.

It compares the weighted volatility with a comfort level for the chosen risk tolerance (25% low, 50% moderate, 80% high), and flags:

- any position over 50% of value;
- bearish positions of at least 10% of value;
- assets without a current price.

It doesn't project returns.
