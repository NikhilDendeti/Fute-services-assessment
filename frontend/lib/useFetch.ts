"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, api } from "./api";

/** GET a path; pass null to skip. Keeps previous data while reloading. */
export function useFetch<T>(path: string | null) {
  const [tick, setTick] = useState(0);
  const key = path === null ? null : `${path}#${tick}`;
  const [state, setState] = useState<{ key: string | null; data?: T; error?: ApiError }>({ key: null });

  useEffect(() => {
    if (path === null) return;
    let cancelled = false;
    api
      .get<T>(path)
      .then((data) => !cancelled && setState({ key, data }))
      .catch((error: ApiError) => !cancelled && setState((s) => ({ key, data: s.data, error })));
    return () => {
      cancelled = true;
    };
  }, [path, key]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  const loading = key !== null && state.key !== key;
  const error = state.key === key ? state.error : undefined;
  return { data: state.data, error, loading, reload };
}
