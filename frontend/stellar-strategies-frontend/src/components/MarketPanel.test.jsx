import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { callsTo, mockApi } from '@/test/fetch-mock';
import { marketData } from '@/test/fixtures';
import MarketPanel from './MarketPanel';

describe('MarketPanel', () => {
  it('shows prices, changes, unavailable assets and the latest ledger', async () => {
    mockApi({ 'GET /market-data': { body: marketData } });
    render(<MarketPanel />);

    const xlm = (await screen.findByText('Stellar Lumens')).closest('tr');
    expect(within(xlm).getByText('$0.1114')).toBeInTheDocument();
    expect(within(xlm).getByText('-2.3%')).toHaveClass('text-red-700');
    expect(within(xlm).getByText('$1.3M')).toBeInTheDocument();

    const mobi = screen.getByText('Mobius').closest('tr');
    expect(within(mobi).getByText('No trades against USDC in the last 24 hours.')).toBeInTheDocument();

    expect(screen.getByText('#66,122,160')).toBeInTheDocument();
    expect(screen.getByText(/Source: Stellar Horizon/)).toBeInTheDocument();
  });

  it('shows an error and loads again on retry', async () => {
    const responses = [{ status: 500, body: { error: 'Internal Server Error', message: 'Something went wrong.' } },
      { body: marketData }];
    const fetchMock = mockApi({ 'GET /market-data': () => responses.shift() });
    render(<MarketPanel />);

    expect(await screen.findByText('Something went wrong.')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }));

    expect(await screen.findByText('Stellar Lumens')).toBeInTheDocument();
    expect(screen.queryByText('Something went wrong.')).not.toBeInTheDocument();
    expect(callsTo(fetchMock, '/market-data')).toHaveLength(2);
  });
});
