import { Info } from 'lucide-react';
import { Alert, AlertDescription } from '@/components/ui/alert';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import MarketPanel from '@/components/MarketPanel';
import PortfolioPanel from '@/components/PortfolioPanel';
import SignalsPanel from '@/components/SignalsPanel';

// Panels stay mounted when hidden so the portfolio form keeps its input.
const keepMounted = { forceMount: true, className: 'data-[state=inactive]:hidden' };

export default function Dashboard() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 p-4 sm:p-6">
      <div className="mx-auto max-w-6xl space-y-6">
        <header>
          <h1 className="mb-2 text-3xl font-bold text-gray-900 sm:text-4xl">Stellar Strategies</h1>
          <p className="text-lg text-gray-600">
            Market data, trend signals and portfolio analysis for Stellar assets, from live DEX trades.
          </p>
        </header>

        <Alert>
          <Info className="h-4 w-4" />
          <AlertDescription>
            Signals are rule-based technical analysis of past prices, not predictions or financial advice.
          </AlertDescription>
        </Alert>

        <Tabs defaultValue="market" className="space-y-4">
          <TabsList className="grid w-full grid-cols-3">
            <TabsTrigger value="market">Market</TabsTrigger>
            <TabsTrigger value="signals">Signals</TabsTrigger>
            <TabsTrigger value="portfolio">Portfolio</TabsTrigger>
          </TabsList>
          <TabsContent value="market" {...keepMounted}><MarketPanel /></TabsContent>
          <TabsContent value="signals" {...keepMounted}><SignalsPanel /></TabsContent>
          <TabsContent value="portfolio" {...keepMounted}><PortfolioPanel /></TabsContent>
        </Tabs>
      </div>
    </div>
  );
}
