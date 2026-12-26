import { useEffect } from "react";
import { getTools } from "../api/tools";
import { useRefresh } from "../hooks/useRefresh";

export const RUN_MS = 2_000;

/** The tools of the workspace, followed closely while one runs. */
export function useTools() {
  const { data, error, retry, put } = useRefresh(getTools);
  const running = Boolean(data?.tools.some((tool) => tool.running));
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(retry, RUN_MS);
    return () => clearInterval(timer);
  }, [running, retry]);
  return { state: data, error, retry, put };
}
