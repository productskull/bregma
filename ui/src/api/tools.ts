import { request, write } from "./client";

export interface CardRow {
  text: string;
  about?: string[];
  lines?: string[];
  number?: number;
}

/** What a tool said. The same form goes to a chat (docs/SUMMARY.md, section 3). */
export interface CardData {
  title: string;
  numbers?: [string, string][];
  bars?: { title: string; items: { name: string; value: number; critical?: boolean }[] }[];
  block?: string[];
  sections?: { title?: string; rows?: CardRow[]; more?: number }[];
  empty?: string;
  footer?: string;
}

export interface ToolInput {
  id: string;
  label: string;
  type: "text" | "number" | "date" | "choice";
  needed: boolean;
  default: string;
  choices: string[];
}

export interface Tool {
  id: string;
  name: string;
  about: string;
  home: boolean;
  /** It brings a page of its own, at /tools/<id>. */
  page: boolean;
  /** `skill`: nothing to run here, an agent fills its card. */
  state: "ready" | "new" | "changed" | "skill" | "broken";
  problem: string;
  run: string[];
  /** Only for a tool that waits for a yes. */
  files: string[];
  mark: string;
  folder: string;
  inputs: ToolInput[];
  running: boolean;
  last: { at: string; ok: boolean; why: string; card: CardData | null } | null;
}

export interface ToolsState {
  exists: boolean;
  tools: Tool[];
}

const one = (id: string) => `/tools/${encodeURIComponent(id)}`;

export const getTools = (signal?: AbortSignal) => request<ToolsState>("/tools", { signal });

export const getToolData = (id: string) => request<{ data: unknown }>(`${one(id)}/data`);

export const runTool = (id: string, inputs: Record<string, string>, token: string) =>
  request<ToolsState>(`${one(id)}/run`, write("POST", { inputs }, token));

export const allowTool = (id: string, mark: string, token: string) =>
  request<ToolsState>(`${one(id)}/allow`, write("POST", { mark }, token));
