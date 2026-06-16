"use client";

// useApiData — generic live-first fetch with demo fallback.
//
// Calls `fetcher` (a typed apiClient method). On a NetworkError (backend
// unreachable) it resolves with `demoFactory()` and marks the source "demo".
// On an ApiError (real 4xx/5xx) it surfaces an error state — mock data must not
// mask a genuine backend failure.

import { useCallback, useEffect, useState } from "react";
import { ApiError, isNetworkError } from "@/lib/api";
import type { DataSource } from "@/types";

export interface ApiDataState<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
  source: DataSource;
  refetch: () => void;
}

export function useApiData<T>(
  fetcher: () => Promise<T>,
  demoFactory: () => T,
  deps: unknown[] = []
): ApiDataState<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [source, setSource] = useState<DataSource>("live");
  const [nonce, setNonce] = useState(0);

  const refetch = useCallback(() => setNonce((n) => n + 1), []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    fetcher()
      .then((result) => {
        if (cancelled) return;
        setData(result);
        setSource("live");
      })
      .catch((err) => {
        if (cancelled) return;
        if (isNetworkError(err)) {
          // Backend unreachable -> bundled demo data.
          setData(demoFactory());
          setSource("demo");
          setError(null);
        } else {
          // Real HTTP error -> surface it.
          const msg =
            err instanceof ApiError
              ? `${err.message} (HTTP ${err.status})`
              : err instanceof Error
                ? err.message
                : "Request failed";
          setError(msg);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nonce, ...deps]);

  return { data, loading, error, source, refetch };
}
