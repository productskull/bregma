import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "../api/client";
import { getViews, putViews } from "../api/tasks";
import type { View, Views } from "../api/taskTypes";

/** The saved views. A change shows at once and is saved after the one before it. */
export function useViews(token: string) {
  const [data, setData] = useState<Views | null>(null);
  const [error, setError] = useState<string | null>(null);
  const version = useRef("");
  const queue = useRef<Promise<void>>(Promise.resolve());

  const load = useCallback(
    () =>
      getViews().then(
        (answer) => {
          version.current = answer.version;
          setData(answer);
        },
        (failure: Error) => setError(failure.message),
      ),
    [],
  );
  useEffect(() => void load(), [load]);

  const save = useCallback(
    (views: View[]) => {
      setData((old) => old && { ...old, views });
      setError(null);
      queue.current = queue.current.then(async () => {
        try {
          version.current = (await putViews(version.current, views, token)).version;
        } catch (failure) {
          const changed = failure instanceof ApiError && failure.code === "changed";
          setError(
            changed
              ? "The views were changed elsewhere, so this was not saved. Try again."
              : `Views not saved. ${(failure as Error).message}`,
          );
          await load();
        }
      });
    },
    [load, token],
  );

  /** After the changes that are still on their way, so none of them is shown undone. */
  const refresh = useCallback(() => {
    queue.current = queue.current.then(load);
  }, [load]);

  return {
    refresh,
    views: data?.views ?? null,
    defaults: data?.defaults ?? [],
    error,
    retry: () => {
      setError(null);
      void load();
    },
    save,
  };
}
