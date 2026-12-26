import { useEffect, useRef, useState } from "react";
import { getWiki, type WikiState } from "../api/wiki";
import { useRefresh } from "../hooks/useRefresh";

export const RUN_MS = 2_000;

/** The state, followed closely during a run. `version` grows when files may have changed. */
export function useWikiState() {
  const { data, error, retry, put } = useRefresh(getWiki);
  const [version, setVersion] = useState(0);
  const before = useRef<WikiState | null>(null);

  useEffect(() => {
    const old = before.current;
    before.current = data;
    if (!old || !data) return;
    const moved = old.running && (!data.running || data.running.done > old.running.done);
    if (moved || data.last !== old.last) setVersion((n) => n + 1);
  }, [data]);

  const running = Boolean(data?.running);
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(retry, RUN_MS);
    return () => clearInterval(timer);
  }, [running, retry]);

  return { state: data, error, retry, put, version };
}

export type Wiki = ReturnType<typeof useWikiState>;
