# Stellar Strategies

Market data, trend signals and portfolio analysis for Stellar assets, computed from live trades on the Stellar DEX.

- **Market:** price, 24-hour change and 24-hour volume of eight Stellar assets against USDC, plus the latest ledger.
- **Signals:** a rule-based trend signal per asset (bullish, bearish or neutral) from 90 days of daily prices, with every rule and its inputs shown.
- **Portfolio:** enter your holdings to see their value at current prices, concentration, stablecoin share, volatility against your risk tolerance, and each position's trend signal.

Every number comes from [Stellar Horizon](https://developers.stellar.org/docs/data/apis/horizon) trade data. When an asset has no recent trades or a request fails, the app says so instead of estimating. Signals describe past price behaviour; they are not predictions or financial advice. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) explains how the data and signals work.

## Project structure

```
├── vercel.json                            # Vercel services and routing
├── backend/stellar-strategies-backend/    # Flask API, served at /api/ai/*
│   ├── src/
│   │   ├── main.py                        # app entry point and error handling
│   │   ├── routes/api.py                  # HTTP endpoints
│   │   ├── stellar_data.py                # Horizon client, failover, asset list, caching
│   │   ├── strategy.py                    # indicators and signal rules
│   │   └── portfolio.py                   # portfolio metrics
│   └── tests/                             # pytest suite (Horizon mocked)
└── frontend/stellar-strategies-frontend/  # React + Vite single-page app, served at /
    └── src/
        ├── components/                    # Dashboard, Market, Signals, Portfolio panels (+ *.test.jsx)
        ├── lib/                           # API client and number formatting (+ *.test.js)
        └── test/                          # Vitest setup, fetch mock and API fixtures
```

## Local development

Requirements: Python 3.12+ and Node.js 22+.

Backend (http://localhost:5000):

```bash
cd backend/stellar-strategies-backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python src/main.py            # FLASK_DEBUG=1 python src/main.py for auto-reload
```

Frontend (http://localhost:5173, proxies `/api/ai` to the backend):

```bash
cd frontend/stellar-strategies-frontend
npm install
npm run dev
```

Checks (all run in CI on every push and pull request):

```bash
cd backend/stellar-strategies-backend && pytest
cd frontend/stellar-strategies-frontend && npm run lint && npm test && npm run build
```

Frontend tests use Vitest and Testing Library with the API mocked; `npm run test:watch` reruns them on change.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `HORIZON_URLS` | `https://horizon.stellar.org` | Comma-separated Horizon servers, tried in order. Add a second server (for example a paid provider's URL, which can include its API key) so the app keeps working when the first is rate limited or down. |
| `PORT` | `5000` | Port for `python src/main.py`. |
| `FLASK_DEBUG` | off | Set to `1` for debug mode and auto-reload in local development. |

On Vercel, set `HORIZON_URLS` under Project Settings → Environment Variables.

## Deploying to Vercel

The repo deploys as one Vercel project with two services (see `vercel.json`): the frontend at `/` and the backend at `/api/ai/*`. The backend is stateless, so there's no database to set up.

1. Import the repo into Vercel with the repo root as the project root.
2. Deploy.

To run both services locally with production routing, run `vercel dev` from the repo root (http://localhost:3000). If it reports that the current Python version doesn't satisfy `Python>=3.12`, uv has picked an older interpreter; run `UV_PYTHON=3.12 vercel dev` instead.

## API

All endpoints are under `/api/ai` and return JSON. Errors look like `{"error": "Bad Request", "message": "..."}`.

| Method | Path | Returns |
| --- | --- | --- |
| GET | `/health` | `{"status": "ok"}` |
| GET | `/assets` | Assets a portfolio can hold |
| GET | `/market-data` | Latest ledger, and price / 24h change / 24h volume per asset |
| GET | `/signals` | Trend signal, rule votes and indicators per asset, plus the method |
| POST | `/portfolio-analysis` | Analysis of `{"holdings": {"XLM": 1000, "USDC": 250}, "risk_tolerance": "low" \| "moderate" \| "high"}` |

`/market-data` and `/signals` are cached by Vercel's CDN for 60 seconds and 10 minutes respectively.

## Not yet built

- Soroswap and DeFindex integration (for example swap routes and vault yields). Earlier versions claimed these, but the data was placeholder text.
- Wallet connection (for example Freighter) to load holdings instead of typing them.
- Backtesting the signal rules against history before trusting them.

## Acknowledgments

Built for Stellar Hacks: Swaps and Vaults with PaltaLabs, hosted on DoraHacks. Thanks to the Stellar Development Foundation, PaltaLabs (Soroswap, DeFindex) and DoraHacks. Open source.
