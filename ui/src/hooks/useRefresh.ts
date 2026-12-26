import { useCallback, useEffect, useRef, useState, type SetStateAction } from "react";

export const REFRESH_MS = 30_000;
/** A request still open after this long is given up, so it cannot block the next one. */
export const GIVE_UP_MS = 20_000;

/**
 * Loads once, then on focus, on becoming visible and every 30 s while visible.
 * A failure keeps the last answer. A new `load` starts over at once and keeps the last answer
 * until it has one, so it must only change when something else is wanted.
 */
export function useRefresh<T>(load: (signal: AbortSignal) => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const current = useRef<{ controller: AbortController; started: number } | null>(null);

  const refresh = useCallback(() => {
    const running = current.current;
    if (running && Date.now() - running.started < GIVE_UP_MS) return;
    running?.controller.abort();
    const mine = { controller: new AbortController(), started: Date.now() };
    current.current = mine;
    // Only the newest request may change what is shown.
    const settle = (apply: () => void) => {
      if (current.current !== mine) return;
      current.current = null;
      apply();
    };
    load(mine.controller.signal).then(
      (answer) =>
        settle(() => {
          setData(answer);
          setError(null);
        }),
      (failure: Error) => settle(() => setError(failure.message)),
    );
  }, [load]);

  useEffect(() => {
    const whenVisible = () => {
      if (document.visibilityState === "visible") refresh();
    };
    refresh();
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", whenVisible);
    const timer = setInterval(whenVisible, REFRESH_MS);
    return () => {
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", whenVisible);
      clearInterval(timer);
      current.current?.controller.abort();
      current.current = null;
    };
  }, [refresh]);

  /** Shows what a write answered. A request still open is older than that, so it is dropped. */
  const put = useCallback((next: SetStateAction<T | null>) => {
    current.current?.controller.abort();
    current.current = null;
    setData(next);
    setError(null);
  }, []);

  return { data, error, retry: refresh, put };
}
