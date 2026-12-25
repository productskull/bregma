import { useCallback, useEffect, useState } from "react";
import { getTask } from "../api/tasks";
import type { TaskDetail } from "../api/taskTypes";

/** The open task with its note, read again whenever the list says the file moved on. */
export function useDetail(name: string, version: string | undefined) {
  const [detail, setDetail] = useState<TaskDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [round, setRound] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    getTask(name, controller.signal).then(
      (answer) => {
        setDetail(answer);
        setError(null);
      },
      (failure: Error) => {
        if (!controller.signal.aborted) setError(failure.message);
      },
    );
    return () => controller.abort();
  }, [name, version, round]);

  const reload = useCallback(() => setRound((n) => n + 1), []);
  return { detail: detail?.name === name ? detail : null, error, reload };
}
