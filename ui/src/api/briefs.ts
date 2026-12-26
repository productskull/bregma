import { request, write } from "./client";

export type Verdict = "clear" | "brief" | "ask";

export interface BriefsState {
  running: { done: number; total: number; since: string; names: string[] } | null;
  problem: { message: string; at: string } | null;
  /** Tasks of the last run that got no brief, with the reason. */
  failed: Record<string, string>;
  result: {
    at: string;
    wanted: boolean;
    clear: number;
    brief: number;
    ask: number;
    failed: number;
  } | null;
  /** `last_day`: a day the text names, while the task has none. */
  briefs: Record<string, { verdict: Verdict; at: string; last_day: string | null }>;
}

export interface Brief {
  verdict: Verdict;
  why: string;
  stands: string;
  start: string;
  decide: string;
  use: { what: string; text: string }[];
  careful: string[];
  question: string;
  sources: string[];
  /** Files that were read only in part, and those there was no space for. */
  cut: string[];
  left_out: string[];
  deadline: { date: string; quote: string } | null;
  at: string;
}

export interface OneBrief {
  name: string;
  brief: Brief | null;
  /** False when the task or a file it names says something else by now. */
  fresh: boolean;
}

export const getBriefs = (signal?: AbortSignal) => request<BriefsState>("/briefs", { signal });

export const getBrief = (name: string, signal?: AbortSignal) =>
  request<OneBrief>(`/briefs/${encodeURIComponent(name)}`, { signal });

/** `null`: every task in Today. */
export const startBriefs = (name: string | null, token: string) =>
  request<BriefsState>(`/briefs/${name ? encodeURIComponent(name) : "today"}`, write("POST", {}, token));
