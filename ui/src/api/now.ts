import { request, write } from "./client";

export interface TasksOnScreen {
  view: string;
  layout: string;
  filters: Record<string, string[]>;
  shown: string[];
  total: number;
  open: string | null;
}

/** What one window shows, see docs/NOW.md. */
export interface OnScreen {
  window: string;
  address: string;
  heading: string;
  active: boolean;
  closed: boolean;
  editing: boolean;
  tasks: TasksOnScreen | null;
}

/** `keepalive` lets the last one leave while the page goes away. */
export const putNow = (said: OnScreen, token: string) =>
  request<{ ok: boolean }>("/now", { ...write("PUT", said, token), keepalive: said.closed });
