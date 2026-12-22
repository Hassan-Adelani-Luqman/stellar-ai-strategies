import { vi } from 'vitest';

// Replaces fetch with a router: `routes['GET /market-data']` (path after /api/ai) gives
// `{ status, body }`, or a function of the parsed request body that returns one.
// A route that is an Error makes fetch reject, as when the network is down.
export function mockApi(routes) {
  const fetchMock = vi.fn(async (url, options = {}) => {
    const key = `${options.method ?? 'GET'} ${String(url).replace(/^\/api\/ai/, '')}`;
    let route = routes[key];
    if (route === undefined) throw new Error(`Unexpected request: ${key}`);
    if (route instanceof Error) throw route;
    if (typeof route === 'function') route = route(options.body ? JSON.parse(options.body) : undefined);
    const { status = 200, body } = route;
    return new Response(typeof body === 'string' ? body : JSON.stringify(body), {
      status,
      headers: { 'Content-Type': typeof body === 'string' ? 'text/html' : 'application/json' },
    });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

export const callsTo = (fetchMock, path) =>
  fetchMock.mock.calls.filter(([url]) => url === `/api/ai${path}`);
