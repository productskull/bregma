import { vi } from "vitest";
import type { Bootstrap, TasksSummary } from "../api/types";

export const bootstrap: Bootstrap = {
  app: { version: "1.2.3", updated: false },
  token: "test-token",
  workspace: {
    name: "Garden",
    path: "/path/to/garden",
    folders: [
      { key: "tasks", path: "beds", exists: true },
      { key: "notes", path: "notes", exists: false },
    ],
  },
  theme: { base: "slate", hue: null, mode: "system", density: "comfortable", zoom: 100 },
  options: {
    bases: [
      { name: "slate", light: "slategray", dark: "lightslategray" },
      { name: "skull-green", light: "green", dark: "lightgreen" },
    ],
    modes: ["system", "light", "dark"],
    densities: ["compact", "comfortable", "spacious"],
    zooms: [90, 100, 110, 125],
  },
  problems: [],
};

export const summary: TasksSummary = {
  folder: { path: "beds", exists: true },
  today: "2026-12-25",
  open: 12,
  overdue: 3,
  due_soon: 4,
  waiting: 2,
  untriaged: 0,
  due: { overdue: 3, today: 1, week: 3, later: 5, none: 0 },
  bad_dates: 0,
  unreadable: 0,
};

export const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status });

export const failure = (status: number, code: string, message: string) =>
  json({ error: { code, message } }, status);

type Handler = (init: RequestInit) => Response | Promise<Response>;

/** Replaces fetch. Keys are addresses under /api/v1. */
export function mockServer(handlers: Record<string, Handler> = {}) {
  const all: Record<string, Handler> = {
    "/bootstrap": () => json(bootstrap),
    "/tasks/summary": () => json(summary),
    "/status": () => json({ version: "1.2.3", problems: [], machines: [] }),
    "/theme": (init) => json(JSON.parse(String(init.body))),
    ...handlers,
  };
  const fetch = vi.fn(async (url: string, init: RequestInit = {}) => {
    const handler = all[url.replace("/api/v1", "")];
    return handler ? handler(init) : failure(404, "not_found", "Unknown address.");
  });
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

export function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: Error) => void;
  const promise = new Promise<T>((yes, no) => {
    resolve = yes;
    reject = no;
  });
  return { promise, resolve, reject };
}
