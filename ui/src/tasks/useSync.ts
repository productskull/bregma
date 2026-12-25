// Keeping two copies in step: starts a sync when the page is opened or looked at again, and
// follows it. The work itself happens in the server.
import { useCallback, useEffect, useRef, useState } from "react";
import { answerSync, getSync, startSync, type SyncState, type Take } from "../api/sync";

export const FOLLOW_MS = 1_000;
export const LOOK_MS = 30_000;

/** `onDone` is called when a sync has ended, because files may have changed. */
export function useSync(token: string, onDone: () => void) {
  const [state, setState] = useState<SyncState | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const done = useRef(onDone);
  useEffect(() => {
    done.current = onDone;
  });
  const before = useRef<SyncState | null>(null);
  const newest = useRef(0);

  const take = useCallback(async (call: () => Promise<SyncState>, tell: boolean) => {
    const mine = ++newest.current;
    try {
      const answer = await call();
      if (mine !== newest.current) return;
      const old = before.current;
      before.current = answer;
      setState(answer);
      if (tell) setFailed(null);
      if (!answer.running && (old?.running || (old && old.last !== answer.last))) done.current();
    } catch (failure) {
      if (tell && mine === newest.current) setFailed((failure as Error).message);
    }
  }, []);

  useEffect(() => {
    const look = () => {
      if (document.visibilityState === "visible") void take(() => startSync(false, token), false);
    };
    look();
    window.addEventListener("focus", look);
    document.addEventListener("visibilitychange", look);
    return () => {
      window.removeEventListener("focus", look);
      document.removeEventListener("visibilitychange", look);
    };
  }, [take, token]);

  const on = state?.on ?? false;
  const running = state?.running ?? false;
  useEffect(() => {
    if (!on) return;
    const follow = () => {
      if (running || document.visibilityState === "visible") void take(getSync, false);
    };
    const timer = setInterval(follow, running ? FOLLOW_MS : LOOK_MS);
    return () => clearInterval(timer);
  }, [on, running, take]);

  return {
    state: on ? state : null,
    failed,
    now: () => void take(() => startSync(true, token), true),
    answer: (answers: { id: string; take: Take }[]) =>
      take(() => answerSync(answers, token), true).then(() => take(getSync, false)),
  };
}

export type Sync = ReturnType<typeof useSync>;
