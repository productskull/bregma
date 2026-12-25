// The only place in the UI that calls the server.
import type { Bootstrap, TasksSummary, Theme } from "./types";

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  /** The whole answer, for errors that carry more than a message. */
  readonly body: unknown;

  constructor(code: string, message: string, status: number, body: unknown = null) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.body = body;
  }
}

const listeners = new Set<() => void>();

/** Called whenever the server says this browser is not signed in. Returns the unsubscribe. */
export function onSignedOut(listener: () => void): () => void {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, { ...init, credentials: "same-origin" });
  } catch {
    throw new ApiError("unreachable", "Bregma did not answer. Is it still running?", 0);
  }
  const body: unknown = await response.json().catch(() => null);
  if (response.status === 401) listeners.forEach((listener) => listener());
  if (!response.ok) {
    const error = (body as { error?: { code?: string; message?: string } } | null)?.error;
    throw new ApiError(
      error?.code ?? "failed",
      error?.message ?? "Something went wrong.",
      response.status,
      body,
    );
  }
  if (body === null) throw new ApiError("failed", "The answer could not be read.", response.status);
  return body as T;
}

export const getBootstrap = () => request<Bootstrap>("/bootstrap");

export const getTasksSummary = (signal?: AbortSignal) =>
  request<TasksSummary>("/tasks/summary", { signal });

export const write = (method: string, body: unknown, token: string): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json", "X-Bregma-Token": token },
  body: JSON.stringify(body),
});

export const putTheme = (theme: Theme, token: string) =>
  request<Theme>("/theme", write("PUT", theme, token));
