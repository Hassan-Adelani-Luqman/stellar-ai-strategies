import { useCallback, useEffect, useState } from 'react';
import { apiRequest } from '@/lib/api';

// Loads a GET endpoint on mount; `reload` fetches it again.
export function useApi(path) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const [reloadCount, setReloadCount] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setState((previous) => ({ ...previous, loading: true, error: null }));
    apiRequest(path).then(
      (data) => {
        if (!cancelled) setState({ data, error: null, loading: false });
      },
      (error) => {
        if (!cancelled) setState((previous) => ({ ...previous, error: error.message, loading: false }));
      },
    );
    return () => {
      cancelled = true;
    };
  }, [path, reloadCount]);

  const reload = useCallback(() => setReloadCount((count) => count + 1), []);
  return { ...state, reload };
}
