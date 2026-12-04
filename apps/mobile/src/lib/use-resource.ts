/**
 * Loads data for a screen with loading, error and reload states. `key`
 * identifies the request: when it changes, the data is reloaded. While a new
 * request is in flight the previous data stays available, so screens do not
 * flash empty on reload.
 */
import { useCallback, useEffect, useRef, useState } from "react";

type Base<T> = { reload: () => void; setData: (data: T) => void };
export type Resource<T> =
  | (Base<T> & { status: "loading"; data: T | null; error: null })
  | (Base<T> & { status: "error"; data: T | null; error: unknown })
  | (Base<T> & { status: "ready"; data: T; error: null });

type Settled<T> = { key: string | null; ok: boolean; data: T | null; error: unknown };

export function useResource<T>(key: string, load: () => Promise<T>): Resource<T> {
  const loader = useRef(load);
  useEffect(() => {
    loader.current = load;
  });
  const [version, setVersion] = useState(0);
  const requestKey = `${key}#${version}`;
  const [settled, setSettled] = useState<Settled<T>>({ key: null, ok: false, data: null, error: null });

  useEffect(() => {
    let cancelled = false;
    loader.current().then(
      (data) => {
        if (!cancelled) setSettled({ key: requestKey, ok: true, data, error: null });
      },
      (error: unknown) => {
        if (!cancelled) setSettled((s) => ({ key: requestKey, ok: false, data: s.data, error }));
      },
    );
    return () => {
      cancelled = true;
    };
  }, [requestKey]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const setData = useCallback((data: T) => setSettled({ key: requestKey, ok: true, data, error: null }), [requestKey]);
  const base = { reload, setData };
  if (settled.key !== requestKey) return { ...base, status: "loading", data: settled.data, error: null };
  if (!settled.ok) return { ...base, status: "error", data: settled.data, error: settled.error };
  return { ...base, status: "ready", data: settled.data as T, error: null };
}
