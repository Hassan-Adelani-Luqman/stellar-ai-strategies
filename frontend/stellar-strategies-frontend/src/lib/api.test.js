import { describe, expect, it } from 'vitest';
import { mockApi } from '@/test/fetch-mock';
import { apiRequest } from './api';

describe('apiRequest', () => {
  it('returns parsed JSON and sends JSON bodies', async () => {
    const fetchMock = mockApi({ 'POST /portfolio-analysis': (body) => ({ body: { echoed: body } }) });
    await expect(apiRequest('/portfolio-analysis', { method: 'POST', body: { a: 1 } }))
      .resolves.toEqual({ echoed: { a: 1 } });
    expect(fetchMock.mock.calls[0][1].headers).toEqual({ 'Content-Type': 'application/json' });
  });

  it("uses the server's error message", async () => {
    mockApi({ 'GET /signals': { status: 400, body: { error: 'Bad Request', message: 'Holdings are required.' } } });
    await expect(apiRequest('/signals')).rejects.toThrow('Holdings are required.');
  });

  it('falls back to the status code when the error has no message', async () => {
    mockApi({ 'GET /signals': { status: 502, body: '<html>Bad gateway</html>' } });
    await expect(apiRequest('/signals')).rejects.toThrow('The server returned an error (502).');
  });

  it('rejects a successful response that is not JSON', async () => {
    mockApi({ 'GET /signals': { body: '<!doctype html>' } });
    await expect(apiRequest('/signals')).rejects.toThrow('The server sent an unexpected response.');
  });

  it('explains network failures', async () => {
    mockApi({ 'GET /signals': new TypeError('Failed to fetch') });
    await expect(apiRequest('/signals')).rejects.toThrow('Could not reach the server.');
  });
});
