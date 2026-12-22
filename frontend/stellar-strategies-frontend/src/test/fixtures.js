export const marketData = {
  generated_at: '2026-12-22T12:00:00+00:00',
  source: 'Stellar Horizon trade aggregations against Circle USDC',
  network: {
    available: true, latest_ledger: 66122160, closed_at: '2026-12-22T11:59:55Z', operations: 512,
    successful_transactions: 200, base_fee_stroops: 100,
  },
  assets: [
    { code: 'USDC', name: 'USD Coin (Circle)', stablecoin: true, available: true, price_usd: 1, change_24h: 0,
      volume_24h_usd: null },
    { code: 'XLM', name: 'Stellar Lumens', stablecoin: false, available: true, price_usd: 0.1114181,
      change_24h: -0.0231, volume_24h_usd: 1_250_000 },
    { code: 'MOBI', name: 'Mobius', stablecoin: false, available: false,
      note: 'No trades against USDC in the last 24 hours.' },
  ],
};

export const signals = {
  generated_at: '2026-12-22T12:00:00+00:00',
  method: {
    summary: 'Three rules each vote.',
    rules: ['Trend: 7-day vs 30-day average.', 'Momentum: 14-day change.', 'RSI: 14-day.'],
    requirements: 'Needs 31 days of history.',
    data: 'Daily candles from Horizon.',
  },
  disclaimer: 'Not financial advice.',
  signals: [
    {
      code: 'XLM', name: 'Stellar Lumens', signal: 'bearish', score: -2, max_score: 3,
      rules: [
        { rule: 'Trend', vote: -1, detail: '7-day average is 4.0% below the 30-day average.' },
        { rule: 'Momentum', vote: -1, detail: 'Down 8.0% over 14 days.' },
        { rule: 'RSI', vote: 0, detail: 'RSI 38 is between 30 and 70.' },
      ],
      indicators: { price_usd: 0.1114, rsi_14: 38.2 },
      volatility_30d_annualized: 0.62, median_daily_volume_usd: 900_000,
    },
    { code: 'EURC', name: 'Euro Coin (Circle)', signal: null, note: 'Pegged to the euro: trend rules do not apply.' },
    { code: 'MOBI', name: 'Mobius', signal: null, note: 'Median daily volume is under $100.' },
  ],
};

export const assets = {
  assets: [
    { code: 'USDC', name: 'USD Coin (Circle)', stablecoin: true },
    { code: 'XLM', name: 'Stellar Lumens', stablecoin: false },
    { code: 'AQUA', name: 'Aquarius', stablecoin: false },
  ],
};

export const portfolioResult = {
  risk_tolerance: 'low',
  total_value_usd: 211.42,
  positions: [
    { code: 'XLM', units: 1000, price_usd: 0.1114, value_usd: 111.42, weight: 0.527,
      volatility_30d_annualized: 0.62, signal: 'bearish' },
    { code: 'USDC', units: 100, price_usd: 1, value_usd: 100, weight: 0.473,
      volatility_30d_annualized: 0, signal: null },
  ],
  metrics: {
    largest_position: { code: 'XLM', weight: 0.527 },
    concentration_hhi: 0.5, effective_positions: 2.0, stablecoin_share: 0.473,
    weighted_volatility_annualized: 0.33, volatility_comfort: 0.25,
  },
  observations: [
    { level: 'attention', text: 'XLM is 53% of the portfolio.' },
    { level: 'info', text: '47% is in stablecoins.' },
  ],
};
