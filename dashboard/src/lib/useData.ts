import { useCallback, useEffect, useState } from "react";
import { api, Unauthorized } from "./api";

export function useData<T>(path: string | null, onUnauthorized: () => void) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!path) return;
    try {
      setData(await api<T>(path));
      setError(null);
    } catch (e) {
      if (e instanceof Unauthorized) onUnauthorized();
      else setError(String(e));
    }
  }, [path, onUnauthorized]);

  useEffect(() => {
    reload();
  }, [reload]);

  return { data, error, reload };
}

export type PageProps = { onUnauthorized: () => void };
