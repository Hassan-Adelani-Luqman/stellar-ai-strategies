// Same-origin path: on Vercel, /api/ai/* is routed to the Flask backend service
// (see vercel.json); in `npm run dev`, Vite proxies /api/ai to localhost:5000.
const API_BASE = '/api/ai';

export async function apiRequest(path, { method = 'GET', body } = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error('Could not reach the server. Check your connection and try again.');
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    // Not JSON: handled below.
  }
  if (!response.ok) {
    throw new Error(data?.message || `The server returned an error (${response.status}).`);
  }
  if (data === null) {
    throw new Error('The server sent an unexpected response.');
  }
  return data;
}
