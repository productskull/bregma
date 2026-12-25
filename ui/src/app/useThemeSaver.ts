import { useCallback, useEffect, useRef, useState } from "react";
import { putTheme } from "../api/client";
import type { Theme } from "../api/types";
import { reloadThemeCss } from "./themeCss";

/** Saves theme changes one after the other, in the order they were made. */
export function useThemeSaver(initial: Theme, token: string) {
  const [theme, setTheme] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const latest = useRef(initial);
  const queue = useRef<Promise<void>>(Promise.resolve());

  useEffect(() => {
    document.documentElement.dataset.density = initial.density;
  }, [initial.density]);

  const changeTheme = useCallback(
    (patch: Partial<Theme>) => {
      const next = { ...latest.current, ...patch };
      latest.current = next;
      setTheme(next);
      queue.current = queue.current.then(async () => {
        try {
          const saved = await putTheme(next, token);
          document.documentElement.dataset.density = saved.density;
          reloadThemeCss();
          if (latest.current === next) setError(null);
        } catch (failure) {
          setError(failure instanceof Error ? failure.message : "Something went wrong.");
        }
      });
    },
    [token],
  );

  return { theme, themeError: error, changeTheme };
}
