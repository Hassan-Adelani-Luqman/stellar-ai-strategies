import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { mockApi } from '@/test/fetch-mock';
import { assets, portfolioResult } from '@/test/fixtures';
import PortfolioPanel from './PortfolioPanel';

async function renderForm(routes = {}) {
  const fetchMock = mockApi({ 'GET /assets': { body: assets }, ...routes });
  render(<PortfolioPanel />);
  await screen.findByLabelText('XLM');
  return fetchMock;
}

describe('PortfolioPanel', () => {
  it('enables analysis only once a positive amount is entered', async () => {
    await renderForm();
    const analyze = screen.getByRole('button', { name: 'Analyze portfolio' });
    expect(analyze).toBeDisabled();

    await userEvent.type(screen.getByLabelText('XLM'), '0');
    expect(analyze).toBeDisabled();

    await userEvent.clear(screen.getByLabelText('XLM'));
    await userEvent.type(screen.getByLabelText('XLM'), '1000');
    expect(analyze).toBeEnabled();
  });

  it('rejects negative amounts', async () => {
    await renderForm();
    await userEvent.type(screen.getByLabelText('XLM'), '1000');
    await userEvent.type(screen.getByLabelText('AQUA'), '-5');
    expect(screen.getByText('Amounts must be numbers of zero or more.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Analyze portfolio' })).toBeDisabled();
  });

  it('sends the holdings and risk tolerance and shows the analysis', async () => {
    let sent;
    await renderForm({
      'POST /portfolio-analysis': (body) => {
        sent = body;
        return { body: portfolioResult };
      },
    });

    await userEvent.type(screen.getByLabelText('XLM'), '1000');
    await userEvent.type(screen.getByLabelText('USDC'), '100');
    await userEvent.click(screen.getByRole('button', { name: 'Low' }));
    expect(screen.getByRole('button', { name: 'Low' })).toHaveAttribute('aria-pressed', 'true');
    await userEvent.click(screen.getByRole('button', { name: 'Analyze portfolio' }));

    expect(await screen.findByText('$211.42')).toBeInTheDocument();
    expect(sent).toEqual({ holdings: { XLM: 1000, USDC: 100 }, risk_tolerance: 'low' });
    expect(screen.getByText('XLM is 53% of the portfolio.')).toBeInTheDocument();
    expect(screen.getByText('Per year; 25% suits low risk')).toBeInTheDocument();
    expect(screen.getAllByRole('row')).toHaveLength(3); // header + two positions
  });

  it("shows the server's error message", async () => {
    await renderForm({
      'POST /portfolio-analysis': { status: 400, body: { error: 'Bad Request', message: 'Unknown asset: FOO.' } },
    });
    await userEvent.type(screen.getByLabelText('XLM'), '1');
    await userEvent.click(screen.getByRole('button', { name: 'Analyze portfolio' }));
    expect(await screen.findByText('Unknown asset: FOO.')).toBeInTheDocument();
  });
});
