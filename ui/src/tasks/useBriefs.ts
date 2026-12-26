// The briefs of the tasks: what was decided for each, and a run, followed closely while it goes.
import { useEffect, useState } from "react";
import { getBrief, getBriefs, startBriefs, type OneBrief } from "../api/briefs";
import { useRefresh } from "../hooks/useRefresh";

export const RUN_MS = 1_500;

export function useBriefs(token: string) {
  const { data: state, retry, put } = useRefresh(getBriefs);
  const [refused, setRefused] = useState<string | null>(null);
  const running = Boolean(state?.running);

  useEffect(() => {
    if (!running) return;
    const timer = setInterval(retry, RUN_MS);
    return () => clearInterval(timer);
  }, [running, retry]);

  /** `null` prepares everything in Today. */
  const start = async (name: string | null) => {
    setRefused(null);
    try {
      put(await startBriefs(name, token));
    } catch (failure) {
      setRefused(failure instanceof Error ? failure.message : "Something went wrong.");
    }
  };

  return { state, running, refused, start };
}

export type Briefs = ReturnType<typeof useBriefs>;

/** The brief of the open task, read again when it was made or the task has changed. */
export function useBrief(name: string, version: string | undefined, at: string | undefined) {
  const [found, setFound] = useState<OneBrief | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    getBrief(name, controller.signal).then(setFound, () => undefined);
    return () => controller.abort();
  }, [name, version, at]);
  return found?.name === name ? found : null;
}
