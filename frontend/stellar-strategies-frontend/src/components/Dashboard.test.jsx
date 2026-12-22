import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { mockApi } from '@/test/fetch-mock';
import { assets, marketData, signals } from '@/test/fixtures';
import Dashboard from './Dashboard';

// Panels are force-mounted; Tailwind hides the inactive ones via data-state.
const panel = (name) => document.getElementById(screen.getByRole('tab', { name }).getAttribute('aria-controls'));

describe('Dashboard', () => {
  it('switches tabs and keeps hidden panels and their input', async () => {
    mockApi({
      'GET /market-data': { body: marketData },
      'GET /signals': { body: signals },
      'GET /assets': { body: assets },
    });
    render(<Dashboard />);

    expect(await within(panel('Market')).findByText('Stellar Lumens')).toBeInTheDocument();
    expect(panel('Market')).toHaveAttribute('data-state', 'active');
    expect(panel('Portfolio')).toHaveAttribute('data-state', 'inactive');

    await userEvent.click(screen.getByRole('tab', { name: 'Portfolio' }));
    expect(panel('Portfolio')).toHaveAttribute('data-state', 'active');
    await userEvent.type(await within(panel('Portfolio')).findByLabelText('XLM'), '250');

    await userEvent.click(screen.getByRole('tab', { name: 'Signals' }));
    expect(panel('Signals')).toHaveAttribute('data-state', 'active');
    expect(within(panel('Signals')).getByText('Three rules each vote.')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('tab', { name: 'Portfolio' }));
    expect(within(panel('Portfolio')).getByLabelText('XLM')).toHaveValue(250);
  });
});
