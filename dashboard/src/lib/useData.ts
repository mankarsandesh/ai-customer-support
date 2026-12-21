import { useCallback, useEffect, useState } from "react";
import { api, Unauthorized } from "./api";
import type { Company } from "./types";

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
      else setError(e instanceof Error ? e.message : String(e));
    }
  }, [path, onUnauthorized]);

  useEffect(() => {
    reload();
  }, [reload]);

  return { data, error, reload, setData };
}

export type PageProps = {
  onUnauthorized: () => void;
  onCompanyChange: (company: Company) => void;
};

/** Run an API call, reporting a lost session and returning the error text on failure. */
export async function attempt(fn: () => Promise<unknown>, onUnauthorized: () => void): Promise<string | null> {
  try {
    await fn();
    return null;
  } catch (e) {
    if (e instanceof Unauthorized) onUnauthorized();
    return e instanceof Error ? e.message : String(e);
  }
}
