import { render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { mockApi } from '@/test/fetch-mock';
import { signals } from '@/test/fixtures';
import SignalsPanel from './SignalsPanel';

const cardFor = (code) => screen.getByText(code, { selector: '[data-slot="card-title"]' }).closest('[data-slot="card"]');

describe('SignalsPanel', () => {
  it('explains the method and shows each rule behind a signal', async () => {
    mockApi({ 'GET /signals': { body: signals } });
    render(<SignalsPanel />);

    expect(await screen.findByText('Three rules each vote.')).toBeInTheDocument();
    expect(screen.getByText('Momentum: 14-day change.')).toBeInTheDocument();

    const xlm = cardFor('XLM');
    expect(within(xlm).getByText('bearish')).toBeInTheDocument();
    expect(within(xlm).getByText(/Net score -2 \(range −3 to \+3\)/)).toBeInTheDocument();
    expect(within(xlm).getByText('Down 8.0% over 14 days.')).toBeInTheDocument();
    expect(within(xlm).getAllByLabelText('Bearish vote')).toHaveLength(2);
    expect(within(xlm).getByLabelText('Neutral vote')).toBeInTheDocument();
    expect(within(xlm).getByText('38')).toBeInTheDocument(); // RSI, rounded
    expect(within(xlm).getByText('62%')).toBeInTheDocument(); // volatility
  });

  it('shows why an asset has no signal', async () => {
    mockApi({ 'GET /signals': { body: signals } });
    render(<SignalsPanel />);

    const mobi = (await screen.findByText('Mobius')).closest('[data-slot="card"]');
    expect(within(mobi).getByText('No signal')).toBeInTheDocument();
    expect(within(mobi).getByText('Median daily volume is under $100.')).toBeInTheDocument();
    expect(within(cardFor('EURC')).getByText(/Pegged to the euro/)).toBeInTheDocument();
  });
});
