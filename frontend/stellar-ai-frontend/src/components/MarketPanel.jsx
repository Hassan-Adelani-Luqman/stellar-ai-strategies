import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { ErrorMessage, RefreshButton } from '@/components/StatusMessages';
import { useApi } from '@/hooks/use-api';
import {
  changeColor, formatChange, formatCompactUsd, formatNumber, formatPrice, formatTime,
} from '@/lib/format';

function NetworkStat({ label, value }) {
  return (
    <div className="rounded-lg border bg-white p-3">
      <div className="text-xs text-gray-500">{label}</div>
      <div className="text-lg font-semibold">{value}</div>
    </div>
  );
}

export default function MarketPanel() {
  const { data, error, loading, reload } = useApi('/market-data');
  const network = data?.network;

  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3">
        <div className="space-y-1.5">
          <CardTitle>Market</CardTitle>
          <CardDescription>
            Prices, 24-hour change and 24-hour volume from trades against USDC on the Stellar DEX.
            {data && <> Updated {formatTime(data.generated_at)}.</>}
          </CardDescription>
        </div>
        <RefreshButton loading={loading} onClick={reload} />
      </CardHeader>
      <CardContent className="space-y-4">
        {error && <ErrorMessage message={error} onRetry={reload} />}

        {network?.available && (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <NetworkStat label="Latest ledger" value={`#${formatNumber(network.latest_ledger)}`} />
            <NetworkStat label="Operations in that ledger" value={formatNumber(network.operations)} />
            <NetworkStat label="Ledger closed" value={formatTime(network.closed_at)} />
          </div>
        )}

        {!data && loading && <Skeleton className="h-64 w-full" />}

        {data && (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Asset</TableHead>
                <TableHead className="text-right">Price</TableHead>
                <TableHead className="text-right">24h change</TableHead>
                <TableHead className="text-right">24h volume</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.assets.map((asset) => (
                <TableRow key={asset.code}>
                  <TableCell>
                    <div className="flex items-center gap-2 font-medium">
                      {asset.code}
                      {asset.stablecoin && <Badge variant="secondary">Stablecoin</Badge>}
                    </div>
                    <div className="text-xs text-gray-500">{asset.name}</div>
                  </TableCell>
                  {asset.available ? (
                    <>
                      <TableCell className="text-right font-mono">{formatPrice(asset.price_usd)}</TableCell>
                      <TableCell className={`text-right font-mono ${changeColor(asset.change_24h)}`}>
                        {formatChange(asset.change_24h)}
                      </TableCell>
                      <TableCell className="text-right font-mono">{formatCompactUsd(asset.volume_24h_usd)}</TableCell>
                    </>
                  ) : (
                    <TableCell colSpan={3} className="text-right text-sm text-gray-500">
                      {asset.note}
                    </TableCell>
                  )}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}

        {data && <p className="text-xs text-gray-500">Source: {data.source}.</p>}
      </CardContent>
    </Card>
  );
}
