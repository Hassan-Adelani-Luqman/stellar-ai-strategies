import { useState } from 'react';
import { AlertTriangle, Info, RefreshCw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Skeleton } from '@/components/ui/skeleton';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { ErrorMessage, SignalBadge } from '@/components/StatusMessages';
import { useApi } from '@/hooks/use-api';
import { apiRequest } from '@/lib/api';
import { formatNumber, formatPercent, formatPrice, formatUsd } from '@/lib/format';

const RISK_LEVELS = [
  { value: 'low', label: 'Low' },
  { value: 'moderate', label: 'Moderate' },
  { value: 'high', label: 'High' },
];

function Metric({ label, value, detail }) {
  return (
    <div className="rounded-lg border bg-white p-3">
      <div className="text-xs text-gray-500">{label}</div>
      <div className="text-xl font-semibold">{value}</div>
      {detail && <div className="text-xs text-gray-500">{detail}</div>}
    </div>
  );
}

function AnalysisResult({ result }) {
  const metrics = result.metrics;
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Metric label="Total value" value={formatUsd(result.total_value_usd)} />
        {metrics && (
          <>
            <Metric
              label="Largest position"
              value={metrics.largest_position.code}
              detail={`${formatPercent(metrics.largest_position.weight)} of value`}
            />
            <Metric
              label="Stablecoin share"
              value={formatPercent(metrics.stablecoin_share)}
              detail={`Spread like ${metrics.effective_positions.toFixed(1)} equal positions`}
            />
            <Metric
              label="Weighted volatility"
              value={formatPercent(metrics.weighted_volatility_annualized)}
              detail={`Per year; ${formatPercent(metrics.volatility_comfort)} suits ${result.risk_tolerance} risk`}
            />
          </>
        )}
      </div>

      {result.observations.length > 0 && (
        <ul className="space-y-2">
          {result.observations.map((observation) => (
            <li
              key={observation.text}
              className={`flex gap-2 rounded-lg p-3 text-sm ${
                observation.level === 'attention' ? 'bg-amber-50 text-amber-900' : 'bg-blue-50 text-blue-900'
              }`}
            >
              {observation.level === 'attention'
                ? <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                : <Info className="mt-0.5 h-4 w-4 shrink-0" />}
              {observation.text}
            </li>
          ))}
        </ul>
      )}

      {result.positions.length > 0 && (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Asset</TableHead>
              <TableHead className="text-right">Units</TableHead>
              <TableHead className="text-right">Price</TableHead>
              <TableHead className="text-right">Value</TableHead>
              <TableHead className="text-right">Share</TableHead>
              <TableHead className="text-right">Volatility</TableHead>
              <TableHead>Trend</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {result.positions.map((position) => (
              <TableRow key={position.code}>
                <TableCell className="font-medium">{position.code}</TableCell>
                <TableCell className="text-right font-mono">{formatNumber(position.units)}</TableCell>
                <TableCell className="text-right font-mono">{formatPrice(position.price_usd)}</TableCell>
                <TableCell className="text-right font-mono">{formatUsd(position.value_usd)}</TableCell>
                <TableCell className="text-right font-mono">{formatPercent(position.weight)}</TableCell>
                <TableCell className="text-right font-mono">{formatPercent(position.volatility_30d_annualized)}</TableCell>
                <TableCell><SignalBadge signal={position.signal} /></TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  );
}

export default function PortfolioPanel() {
  const assets = useApi('/assets');
  const [amounts, setAmounts] = useState({});
  const [riskTolerance, setRiskTolerance] = useState('moderate');
  const [analysis, setAnalysis] = useState({ result: null, error: null, loading: false });

  const holdings = Object.fromEntries(
    Object.entries(amounts)
      .map(([code, text]) => [code, Number(text)])
      .filter(([, units]) => Number.isFinite(units) && units > 0),
  );
  const hasInvalidAmount = Object.values(amounts).some(
    (text) => text.trim() !== '' && !(Number.isFinite(Number(text)) && Number(text) >= 0),
  );
  const canAnalyze = Object.keys(holdings).length > 0 && !hasInvalidAmount && !analysis.loading;

  const analyze = async (event) => {
    event.preventDefault();
    setAnalysis((previous) => ({ ...previous, loading: true, error: null }));
    try {
      const result = await apiRequest('/portfolio-analysis', {
        method: 'POST',
        body: { holdings, risk_tolerance: riskTolerance },
      });
      setAnalysis({ result, error: null, loading: false });
    } catch (error) {
      setAnalysis((previous) => ({ ...previous, error: error.message, loading: false }));
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Portfolio</CardTitle>
        <CardDescription>
          Enter how many units of each asset you hold. The analysis values them at current DEX prices and
          describes concentration, stablecoin share, volatility and trend signals. Nothing is stored.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        {assets.error && <ErrorMessage message={assets.error} onRetry={assets.reload} />}
        {!assets.data && assets.loading && <Skeleton className="h-40 w-full" />}

        {assets.data && (
          <form onSubmit={analyze} className="space-y-4">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
              {assets.data.assets.map((asset) => (
                <div key={asset.code} className="space-y-1">
                  <Label htmlFor={`amount-${asset.code}`} title={asset.name}>{asset.code}</Label>
                  <Input
                    id={`amount-${asset.code}`}
                    type="number"
                    inputMode="decimal"
                    min="0"
                    step="any"
                    placeholder="0"
                    value={amounts[asset.code] ?? ''}
                    onChange={(event) => setAmounts((previous) => ({ ...previous, [asset.code]: event.target.value }))}
                  />
                </div>
              ))}
            </div>

            <fieldset className="space-y-2">
              <legend className="text-sm font-medium">Risk tolerance</legend>
              <div className="flex flex-wrap gap-2">
                {RISK_LEVELS.map((level) => (
                  <Button
                    key={level.value}
                    type="button"
                    size="sm"
                    variant={riskTolerance === level.value ? 'default' : 'outline'}
                    aria-pressed={riskTolerance === level.value}
                    onClick={() => setRiskTolerance(level.value)}
                  >
                    {level.label}
                  </Button>
                ))}
              </div>
            </fieldset>

            {hasInvalidAmount && <p className="text-sm text-red-700">Amounts must be numbers of zero or more.</p>}

            <Button type="submit" disabled={!canAnalyze}>
              {analysis.loading && <RefreshCw className="h-4 w-4 animate-spin" />}
              Analyze portfolio
            </Button>
          </form>
        )}

        {analysis.error && <ErrorMessage message={analysis.error} />}
        {analysis.result && <AnalysisResult result={analysis.result} />}
      </CardContent>
    </Card>
  );
}
