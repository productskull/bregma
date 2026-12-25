import { useSearchParams } from "react-router";
import type { View } from "../api/taskTypes";
import { fromParams, toParams } from "./views";

/** The screen is in the address: the view, what differs from it and the open task. */
export function useAddress(views: View[]) {
  const [params, setParams] = useSearchParams();
  const { saved, screen, task } = fromParams(params, views);
  return {
    saved,
    screen,
    task,
    setScreen: (next: View, replace = false) =>
      setParams(toParams(next, saved, task), { replace }),
    /** Shows a view as saved: after choosing it, saving or resetting. */
    show: (view: View, replace = false) => setParams(toParams(view, view, task), { replace }),
    openTask: (name: string | null, replace = false) =>
      setParams(toParams(screen, saved, name), { replace }),
  };
}
