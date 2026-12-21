import { Minus, TrendingDown, TrendingUp } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { ErrorMessage, RefreshButton, SignalBadge } from '@/components/StatusMessages';
import { useApi } from '@/hooks/use-api';
import { formatCompactUsd, formatPercent, formatPrice, formatTime } from '@/lib/format';

function VoteIcon({ vote }) {
  if (vote > 0) return <TrendingUp className="mt-0.5 h-4 w-4 shrink-0 text-green-700" aria-label="Bullish vote" />;
  if (vote < 0) return <TrendingDown className="mt-0.5 h-4 w-4 shrink-0 text-red-700" aria-label="Bearish vote" />;
  return <Minus className="mt-0.5 h-4 w-4 shrink-0 text-gray-500" aria-label="Neutral vote" />;
}

function Metric({ label, value }) {
  return (
    <div>
      <div className="text-xs text-gray-500">{label}</div>
      <div className="font-mono text-sm">{value}</div>
    </div>
  );
}

function SignalCard({ item }) {
  const indicators = item.indicators;
  return (
    <Card className="gap-3">
      <CardHeader className="flex flex-row items-start justify-between gap-2">
        <div>
          <CardTitle className="text-lg">{item.code}</CardTitle>
          <CardDescription>{item.name}</CardDescription>
        </div>
        <SignalBadge signal={item.signal} />
      </CardHeader>
      <CardContent className="space-y-3">
        {item.signal ? (
          <>
            <div className="text-sm text-gray-600">
              Net score {item.score > 0 ? '+' : ''}{item.score} (range −{item.max_score} to +{item.max_score})
            </div>
            <ul className="space-y-2">
              {item.rules.map((rule) => (
                <li key={rule.rule} className="flex gap-2 text-sm">
                  <VoteIcon vote={rule.vote} />
                  <span>
                    <span className="font-medium">{rule.rule}:</span> {rule.detail}
                  </span>
                </li>
              ))}
            </ul>
            <div className="grid grid-cols-2 gap-2 border-t pt-3">
              <Metric label="Price" value={formatPrice(indicators.price_usd)} />
              <Metric label="RSI (14d)" value={indicators.rsi_14?.toFixed(0) ?? '—'} />
              <Metric label="Volatility (30d, yearly)" value={formatPercent(item.volatility_30d_annualized)} />
              <Metric label="Median daily volume" value={formatCompactUsd(item.median_daily_volume_usd)} />
            </div>
          </>
        ) : (
          <p className="text-sm text-gray-600">{item.note}</p>
        )}
      </CardContent>
    </Card>
  );
}

export default function SignalsPanel() {
  const { data, error, loading, reload } = useApi('/signals');

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3">
          <div className="space-y-1.5">
            <CardTitle>Trend signals</CardTitle>
            <CardDescription>
              Rule-based technical analysis of daily prices. Every rule and its inputs are shown.
              {data && <> Updated {formatTime(data.generated_at)}.</>}
            </CardDescription>
          </div>
          <RefreshButton loading={loading} onClick={reload} />
        </CardHeader>
        {data && (
          <CardContent className="space-y-2 text-sm text-gray-700">
            <p>{data.method.summary}</p>
            <ul className="list-disc space-y-1 pl-5">
              {data.method.rules.map((rule) => <li key={rule}>{rule}</li>)}
            </ul>
            <p>{data.method.requirements} {data.method.data}</p>
          </CardContent>
        )}
      </Card>

      {error && <ErrorMessage message={error} onRetry={reload} />}
      {!data && loading && <Skeleton className="h-64 w-full" />}

      {data && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {data.signals.map((item) => <SignalCard key={item.code} item={item} />)}
        </div>
      )}
    </div>
  );
}
