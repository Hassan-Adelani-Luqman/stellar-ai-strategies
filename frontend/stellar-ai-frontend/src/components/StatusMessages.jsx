import { AlertTriangle, RefreshCw } from 'lucide-react';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';

export function ErrorMessage({ message, onRetry }) {
  return (
    <Alert variant="destructive">
      <AlertTriangle className="h-4 w-4" />
      <AlertDescription className="flex flex-wrap items-center gap-3">
        <span>{message}</span>
        {onRetry && (
          <Button size="sm" variant="outline" onClick={onRetry}>
            Try again
          </Button>
        )}
      </AlertDescription>
    </Alert>
  );
}

export function RefreshButton({ loading, onClick, label = 'Refresh' }) {
  return (
    <Button size="sm" variant="outline" onClick={onClick} disabled={loading}>
      <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
      {label}
    </Button>
  );
}

const SIGNAL_STYLES = {
  bullish: 'bg-green-100 text-green-800 border-green-200',
  bearish: 'bg-red-100 text-red-800 border-red-200',
  neutral: 'bg-gray-100 text-gray-800 border-gray-200',
};

export function SignalBadge({ signal }) {
  if (!signal) {
    return <Badge variant="outline" className="text-gray-500">No signal</Badge>;
  }
  return (
    <Badge variant="outline" className={`capitalize ${SIGNAL_STYLES[signal]}`}>
      {signal}
    </Badge>
  );
}
